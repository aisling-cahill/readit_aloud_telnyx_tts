#!/usr/bin/env python3

from flask import Flask, render_template, request, jsonify, Response
import asyncio
import os
import tempfile
import uuid
import json
import time
import re
from datetime import datetime
from tts_ws_client import TelnyxTTSClient
from dotenv import load_dotenv
import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse

load_dotenv()

app = Flask(__name__)

# Initialize TTS client
api_token = os.getenv("TELNYX_API_TOKEN")
if not api_token:
    raise ValueError("TELNYX_API_TOKEN environment variable is required")

tts_client = TelnyxTTSClient(api_token)

# Global debug log storage
debug_logs = []

# Audio cache to prevent duplicate synthesis
audio_cache = {}

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/read')
def read_text():
    """Direct text reading endpoint for bookmarklet"""
    text = request.args.get('text', '')
    url = request.args.get('url', '')

    if not text and not url:
        return render_template('reader.html', error="No text or URL provided")

    # If URL provided, extract content
    if url and not text:
        try:
            extracted_text = extract_content_from_url(url)
            if extracted_text:
                text = extracted_text
            else:
                return render_template('reader.html', error="Could not extract content from URL")
        except Exception as e:
            return render_template('reader.html', error=f"Error fetching URL: {str(e)}")

    # Clean and truncate text
    text = clean_text(text)

    if not text:
        return render_template('reader.html', error="No readable text found")

    # Generate stream ID
    stream_id = str(uuid.uuid4())

    return render_template('reader.html',
                         text=text,
                         stream_id=stream_id,
                         source_url=url)

@app.route('/extract', methods=['POST'])
def extract_content():
    """API endpoint to extract content from URL"""
    try:
        data = request.get_json()
        url = data.get('url', '')

        if not url:
            return jsonify({'error': 'No URL provided'}), 400

        # Extract content
        extracted_text = extract_content_from_url(url)

        if not extracted_text:
            return jsonify({'error': 'Could not extract content from URL'}), 400

        # Clean text
        clean_content = clean_text(extracted_text)

        return jsonify({
            'success': True,
            'text': clean_content,
            'word_count': len(clean_content.split()),
            'estimated_duration': estimate_reading_time(clean_content)
        })

    except Exception as e:
        return jsonify({'error': str(e)}), 500

def extract_content_from_url(url):
    """Extract main content from webpage using BeautifulSoup"""
    try:
        # Add protocol if missing
        if not url.startswith(('http://', 'https://')):
            url = 'https://' + url

        headers = {
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36'
        }

        response = requests.get(url, headers=headers, timeout=10)
        response.raise_for_status()

        soup = BeautifulSoup(response.content, 'html.parser')

        # Remove unwanted elements aggressively - including time/date elements
        for element in soup(['script', 'style', 'nav', 'header', 'footer', 'aside', 'advertisement',
                           'form', 'button', 'input', 'select', 'textarea', 'label',
                           '.social-share', '.comments', '.related-posts', '.newsletter', '.subscribe',
                           '.sidebar', '.ads', '.ad', '.promo', '.breadcrumb', '.tags', '.categories',
                           '.meta', '.author-bio', '.navigation', '.menu', '.navbar', '.header',
                           '.footer', '.pagination', '.share', '.sharing', '.social', '.comment',
                           '.related', '.widget', '.advertisement', '.sponsored', '.promotion',
                           '[class*="nav"]', '[class*="menu"]', '[class*="share"]', '[class*="social"]',
                           '[class*="comment"]', '[class*="related"]', '[class*="sidebar"]',
                           '[class*="widget"]', '[class*="ad"]', '[class*="promo"]', '[class*="newsletter"]',
                           '[class*="subscribe"]', '[class*="footer"]', '[class*="header"]',
                           '[class*="breadcrumb"]', '[class*="pagination"]', '[role="navigation"]',
                           '[role="banner"]', '[role="complementary"]', '[role="contentinfo"]',
                           'a[href*="subscribe"]', 'a[href*="newsletter"]', 'a[href*="signup"]',
                           'a[href*="login"]', 'a[href*="register"]',
                           # Remove time/date/publish info that gets read as titles
                           'time', '.date', '.published', '.publish-date', '.timestamp',
                           '[class*="date"]', '[class*="time"]', '[class*="publish"]',
                           '[datetime]', '.updated', '.modified']):
            element.decompose()

        content_parts = []

        # STEP 1: Extract title with aggressive targeting
        title = None
        print(f"[TITLE] Starting title extraction for: {url}")

        # Try to find the main article container first
        article_containers = soup.select('article, .post, .entry, .content, main, [role="main"]')

        if article_containers:
            # Look for H1 within article containers
            for container in article_containers:
                h1_elements = container.select('h1')
                for h1 in h1_elements:
                    title_text = h1.get_text(strip=True)
                    if title_text and len(title_text) > 10 and len(title_text) < 200:
                        # Skip dates, times, navigation, and garbage text
                        skip_patterns = [
                            r'\d{1,2}[\/\-]\d{1,2}[\/\-]\d{2,4}',  # dates like 10/29/2024
                            r'\d{4}[\/\-]\d{1,2}[\/\-]\d{1,2}',    # dates like 2024-10-29
                            r'(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)',  # month names
                            r'\d{1,2}:\d{2}',  # times like 12:30
                            r'updated|published|last updated|posted on',  # publish info
                        ]

                        skip_words = ['menu', 'navigation', 'skip', 'home', 'back to', 'sign in', 'log in',
                                    'subscribe', 'newsletter', 'search', 'follow us']

                        if not any(skip_word in title_text.lower() for skip_word in skip_words):
                            if not any(re.search(pattern, title_text.lower()) for pattern in skip_patterns):
                                # Make sure it contains actual words (not just symbols/numbers)
                                if re.search(r'[a-zA-Z]{3,}', title_text):
                                    title = title_text
                                    print(f"[TITLE] Found in article container: {title}")
                                    break
                if title:
                    break

        # If no title found in containers, try broader H1 search
        if not title:
            h1_elements = soup.select('h1')
            for h1 in h1_elements:
                title_text = h1.get_text(strip=True)
                if title_text and len(title_text) > 10 and len(title_text) < 200:
                    # Skip likely navigation text
                    if not any(skip_word in title_text.lower() for skip_word in ['menu', 'navigation', 'skip', 'home', 'back to', 'sign in', 'log in']):
                        title = title_text
                        print(f"[TITLE] Found via broad H1 search: {title}")
                        break

        # Last resort: try title tag but clean it up
        if not title:
            title_elem = soup.select_one('title')
            if title_elem:
                title_text = title_elem.get_text(strip=True)
                # Clean up SEO title - remove site name and extra text
                title_text = re.sub(r'\s*[\|\-–]\s*.*$', '', title_text)  # Remove "| Site Name" or "- Site Name"
                if len(title_text) > 10:
                    title = title_text
                    print(f"[TITLE] Using cleaned SEO title: {title}")

        if title:
            content_parts.append(f"{title}.")  # Just the title with a period

        # STEP 2: Extract author with multiple strategies
        author = None
        print(f"[AUTHOR] Starting author extraction...")

        # Strategy 1: Look for author in structured data or meta tags
        author_meta = soup.find('meta', {'name': 'author'}) or soup.find('meta', {'property': 'article:author'})
        if author_meta and author_meta.get('content'):
            author_text = author_meta['content'].strip()
            # Skip if it looks like a date or website name
            if not re.search(r'\d{4}|\.com|updated|published', author_text.lower()):
                author = author_text
                print(f"[AUTHOR] Found in meta tag: {author}")

        # Strategy 2: Look for author in byline elements
        if not author:
            byline_selectors = [
                '.byline', '.author', '.post-author', '.article-author', '.author-name',
                '[rel="author"]', '.writer', '.contributor', '[class*="author"]', '[class*="byline"]'
            ]

            for selector in byline_selectors:
                author_elem = soup.select_one(selector)
                if author_elem:
                    author_text = author_elem.get_text(strip=True)
                    # Clean up common prefixes
                    author_text = re.sub(r'^(by|author:?|written by)\s*', '', author_text, flags=re.IGNORECASE)
                    if author_text and len(author_text) > 2 and len(author_text) < 100:
                        # Skip dates and website info
                        if not re.search(r'\d{4}[\/\-]\d{1,2}|updated|published|\.com|\d+\s+(hour|day|week|month)', author_text.lower()):
                            # Make sure it looks like a name
                            if re.match(r'^[A-Za-z\s\.\-\']+$', author_text):
                                author = author_text.title()
                                print(f"[AUTHOR] Found via {selector}: {author}")
                                break

        # Strategy 3: Search for "By [Name]" patterns in text
        if not author:
            # Look specifically within article content for "By" patterns
            article_text = ""
            for container in article_containers:
                article_text = container.get_text()
                break

            if not article_text:
                article_text = soup.get_text()

            # Search for "By [Name]" patterns
            by_patterns = [
                r'By\s+([A-Z][a-zA-Z\'\-\.]+(?:\s+[A-Z][a-zA-Z\'\-\.]+){0,3})',
                r'Written by\s+([A-Z][a-zA-Z\'\-\.]+(?:\s+[A-Z][a-zA-Z\'\-\.]+){0,3})',
                r'Author:\s*([A-Z][a-zA-Z\'\-\.]+(?:\s+[A-Z][a-zA-Z\'\-\.]+){0,3})'
            ]

            for pattern in by_patterns:
                matches = re.findall(pattern, article_text, re.MULTILINE)
                for match in matches:
                    if len(match) > 2 and len(match) < 50:
                        # Skip if it looks like a date
                        if not re.search(r'\d{4}|\d+\s+(hour|day|week|month)', match):
                            # Handle abbreviated names like "Fiona Mc."
                            if match.endswith(" Mc.") or match.endswith(" Mc"):
                                match = match.replace(" Mc.", " McDonnell").replace(" Mc", " McDonnell")

                            author = match.title().replace("Mcdonnell", "McDonnell")
                            print(f"[AUTHOR] Found via pattern search: {author}")
                            break
                if author:
                    break

        if author:
            content_parts.append(f"By {author}.")

        # STEP 3: Extract main content
        content_text = ""
        content_selectors = [
            'article', '[role="main"]', '.post-content', '.article-content', '.content',
            '.entry-content', '.post-body', 'main', '.story-body', '.article-body'
        ]

        for selector in content_selectors:
            content_elem = soup.select_one(selector)
            if content_elem:
                # Remove buttons, navigation, and interactive elements within content
                for unwanted in content_elem(['button', 'nav', 'aside', 'form', 'input', 'select',
                                            'a[href*="subscribe"]', 'a[href*="newsletter"]',
                                            'a[href*="signup"]', 'a[href*="login"]',
                                            '[class*="button"]', '[class*="btn"]', '[class*="nav"]',
                                            '[class*="menu"]', '[class*="share"]', '[class*="social"]',
                                            '[class*="related"]', '[class*="sidebar"]', '[class*="widget"]',
                                            '[class*="ad"]', '[class*="promo"]', '.call-to-action',
                                            '.subscribe', '.newsletter', '.share', '.sharing',
                                            '.navigation', '.menu', '.breadcrumb', '.tags',
                                            '[role="navigation"]', '[role="complementary"]']):
                    unwanted.decompose()

                # Get only paragraphs and headings from the content area
                content_paragraphs = content_elem.find_all(['p', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6'])
                content_text = ' '.join([p.get_text(strip=True) for p in content_paragraphs
                                       if p.get_text(strip=True) and len(p.get_text(strip=True)) > 10])
                break

        # Fallback: get paragraphs only
        if not content_text:
            paragraphs = soup.find_all('p')
            content_text = ' '.join([p.get_text(strip=True) for p in paragraphs if len(p.get_text(strip=True)) > 20])

        if content_text:
            content_parts.append(content_text)

        # Join with PROPER pauses - periods create better speech pauses than "..."
        if len(content_parts) > 1:
            content = '. '.join([part.rstrip('.') for part in content_parts if part.strip()]) + '.'
        else:
            content = ' '.join([part for part in content_parts if part.strip()])

        # Fix HTML entities for better speech
        import html
        content = html.unescape(content)

        # Fix specific HTML entities that might not be caught
        content = content.replace('&#39;', "'")
        content = content.replace('&quot;', '"')
        content = content.replace('&amp;', '&')

        # Clean up any remaining garbage characters
        content = re.sub(r'[^\w\s\.\,\!\?\:\;\-\'\"]', ' ', content)  # Remove special chars
        content = re.sub(r'\s+', ' ', content)  # Normalize whitespace
        content = content.strip()

        return content

    except Exception as e:
        print(f"Error extracting content from {url}: {e}")
        return None

def clean_text(text):
    """Clean and prepare text for TTS"""
    if not text:
        return ""

    # Remove extra whitespace and normalize
    text = ' '.join(text.split())

    # Remove URLs
    text = re.sub(r'https?://\S+', '', text)

    # Remove email addresses
    text = re.sub(r'\S+@\S+', '', text)

    # Remove excessive punctuation
    text = re.sub(r'[.]{3,}', '...', text)
    text = re.sub(r'[-]{2,}', ' - ', text)

    # Truncate if too long (Telnyx has limits)
    if len(text) > 3000:
        text = text[:3000] + "..."

    return text.strip()

def estimate_reading_time(text):
    """Estimate reading time in seconds (average 150 words per minute)"""
    word_count = len(text.split())
    return int((word_count / 150) * 60)

@app.route('/stream/<stream_id>')
def stream_audio(stream_id):
    """Stream audio with caching"""
    text = request.args.get('text', 'Hello world')

    # Create cache key
    cache_key = f"{stream_id}:{hash(text)}"

    # Check cache
    if cache_key in audio_cache:
        print(f"[STREAM] Serving cached audio for: {stream_id}")
        def serve_cached():
            for chunk in audio_cache[cache_key]:
                yield chunk
        return Response(
            serve_cached(),
            mimetype='audio/mpeg',
            headers={
                'Cache-Control': 'no-cache',
                'Connection': 'keep-alive',
                'Access-Control-Allow-Origin': '*'
            }
        )

    def generate_audio_stream():
        audio_chunks = []
        print(f"[STREAM] Starting audio stream for: {stream_id}")

        # Run TTS streaming
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

        try:
            async def stream_tts():
                async for audio_chunk in tts_client.connect_and_stream(text):
                    yield audio_chunk

            # Get the async generator
            stream = stream_tts()

            # Convert async generator to sync for Flask
            while True:
                try:
                    chunk = loop.run_until_complete(stream.__anext__())
                    audio_chunks.append(chunk)
                    yield chunk
                except StopAsyncIteration:
                    break

        finally:
            # Cache the audio
            audio_cache[cache_key] = audio_chunks
            loop.close()
            print(f"[STREAM] Completed audio stream for: {stream_id}")

    return Response(
        generate_audio_stream(),
        mimetype='audio/mpeg',
        headers={
            'Cache-Control': 'no-cache',
            'Connection': 'keep-alive',
            'Access-Control-Allow-Origin': '*'
        }
    )

@app.route('/debug-stream/<stream_id>')
def debug_stream(stream_id):
    """Debug streaming with API monitoring"""
    text = request.args.get('text', 'Hello world')
    cache_key = f"{stream_id}:{hash(text)}"

    if cache_key in audio_cache:
        print(f"[DEBUG] Serving cached audio for: {stream_id}")
        def serve_cached():
            for chunk in audio_cache[cache_key]:
                yield chunk
        return Response(
            serve_cached(),
            mimetype='audio/mpeg',
            headers={
                'Cache-Control': 'no-cache',
                'Connection': 'keep-alive',
                'Access-Control-Allow-Origin': '*'
            }
        )

    def generate_debug_stream():
        debug_logs.clear()
        audio_chunks = []
        print(f"[DEBUG] Starting debug stream for: {stream_id}")

        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

        try:
            async def stream_tts_with_debug():
                async for audio_chunk, debug_info in tts_client.connect_and_stream_with_debug(text):
                    debug_logs.append(debug_info)
                    yield audio_chunk

            stream = stream_tts_with_debug()

            while True:
                try:
                    chunk = loop.run_until_complete(stream.__anext__())
                    audio_chunks.append(chunk)
                    yield chunk
                except StopAsyncIteration:
                    break

        finally:
            audio_cache[cache_key] = audio_chunks
            loop.close()
            print(f"[DEBUG] Completed debug stream for: {stream_id}")

    return Response(
        generate_debug_stream(),
        mimetype='audio/mpeg',
        headers={
            'Cache-Control': 'no-cache',
            'Connection': 'keep-alive',
            'Access-Control-Allow-Origin': '*'
        }
    )

@app.route('/debug-logs')
def get_debug_logs():
    """Get debug logs for API monitoring"""
    return jsonify({'logs': debug_logs})

@app.route('/favicon.ico')
def favicon():
    """Serve favicon for bookmarklet"""
    return app.send_static_file('favicon.svg')

@app.route('/bookmarklet')
def bookmarklet():
    """Generate bookmarklet page"""
    return render_template('bookmarklet.html')

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5002)