# ReadIt Aloud - Telnyx TTS

A smart bookmarklet that converts any web article into high-quality AI speech using Telnyx's Text-to-Speech API.

## 🎧 What It Does

**ReadIt Aloud** is a bookmarklet that instantly transforms any web article into professional AI speech. Simply drag the bookmarklet to your browser, click it on any article, and listen to clean, natural-sounding audio.

## ✨ Key Features

- **🎯 Smart Content Extraction**: Automatically detects and reads only article content (title, author, main text) while filtering out navigation, ads, and clutter
- **🎵 Premium AI Voice**: Powered by Telnyx's high-quality TTS API with natural-sounding voices
- **⚡ Real-time Streaming**: Audio streams as it's generated - no waiting for downloads
- **🌍 Works Everywhere**: Compatible with news sites, blogs, Medium, documentation, and any text-heavy website
- **📱 Mobile-Friendly**: Compact interface that works on any device
- **🔊 Full Control**: Standard audio controls with play, pause, seek, and volume

## 🚀 Quick Start

### 1. Prerequisites

- Python 3.7+
- Telnyx API Token ([Get one here](https://portal.telnyx.com/))

### 2. Installation

```bash
git clone https://github.com/aisling-cahill/readit_aloud_telnyx_tts.git
cd readit_aloud_telnyx_tts
pip install -r requirements.txt
```

### 3. Configuration

Create a `.env` file in the project root:

```bash
TELNYX_API_TOKEN=your_telnyx_api_token_here
```

### 4. Run the App

```bash
python app.py
```

The app will be available at `http://localhost:5002`

### 5. Install the Bookmarklet

1. Visit `http://localhost:5002` in your browser
2. Drag the **"🎧 ReadIt Aloud"** button to your bookmarks bar
3. Navigate to any article and click the bookmarklet
4. Enjoy high-quality AI narration!

## 🛠️ Technical Features

### Smart Content Extraction
- **Article Detection**: Prioritizes H1 titles within article containers over SEO titles
- **Author Recognition**: Multi-strategy author detection using meta tags, bylines, and text patterns
- **Noise Filtering**: Removes navigation, ads, social sharing, and promotional content
- **Content Cleaning**: Filters out dates, timestamps, and non-article text

### Audio Processing
- **WebSocket Streaming**: Real-time audio generation using Telnyx WebSocket API
- **Retry Logic**: Automatic retry with exponential backoff for reliability
- **Caching**: Intelligent audio caching to prevent duplicate synthesis
- **Error Handling**: Graceful fallbacks with user-friendly error messages

### Performance Optimizations
- **Frame Size Management**: Handles large audio frames without connection drops
- **Connection Pooling**: Efficient WebSocket connection management
- **Debug Monitoring**: Real-time API communication tracking

## 🎨 Design

- **Telnyx Green Gradient**: Beautiful #00E3AA to #00B894 color scheme
- **Responsive Interface**: Works seamlessly on desktop and mobile
- **Audio-Focused UI**: Clean, minimal design that puts audio controls first
- **Professional Branding**: Clear Telnyx TTS attribution and AI badging

## 📋 Requirements

```
Flask==3.0.0
requests==2.31.0
beautifulsoup4==4.12.2
websockets==12.0
python-dotenv==1.0.0
```

## 🔧 Configuration Options

The app supports these environment variables:

- `TELNYX_API_TOKEN`: Your Telnyx API token (required)
- `FLASK_ENV`: Set to 'development' for debug mode
- `PORT`: Server port (default: 5002)

## 🌟 Use Cases

- **Accessibility**: Listen to articles while commuting or multitasking
- **Learning**: Audio consumption for better retention
- **Productivity**: Turn reading time into listening time
- **Content Creation**: Generate audio versions of written content
- **Language Learning**: Hear proper pronunciation of articles

## 🔒 Privacy & Security

- **Local Processing**: All content extraction happens locally
- **No Data Storage**: Articles are not stored or logged
- **Secure API**: Direct communication with Telnyx TTS API
- **No Tracking**: No analytics or user tracking

## 🤝 Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

## 📄 License

This project is licensed under the MIT License.

## 🆘 Support

For issues related to:
- **Telnyx API**: Check [Telnyx Documentation](https://developers.telnyx.com/)
- **This Project**: Open an issue on GitHub

---

**🤖 Powered by [Telnyx Text-to-Speech API](https://telnyx.com/products/text-to-speech)**

Transform any article into beautiful AI speech with just one click!