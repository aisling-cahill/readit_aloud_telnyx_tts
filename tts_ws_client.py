import asyncio
import websockets
import json
import base64
import os
import ssl
from datetime import datetime
from typing import AsyncGenerator, Optional


class TelnyxTTSClient:
    def __init__(self, api_token: str):
        self.api_token = api_token
        self.base_ws_url = "wss://api.telnyx.com/v2/text-to-speech/speech"
        self.headers = {
            "Authorization": f"Bearer {api_token}",
            "User-Agent": "TelnyxTTS/1.0"
        }

    async def connect_and_stream(
        self,
        text: str,
        voice_id: str = "Telnyx.NaturalHD.astra",
        provider: str = "telnyx",
        speed: float = 0.75
    ) -> AsyncGenerator[bytes, None]:
        # Add speed parameter (0.5 = slow, 1.0 = normal, 1.5 = fast)
        ws_url = f"{self.base_ws_url}?voice={voice_id}&speed={speed}"
        print(f"[TELNYX] Connecting to: {ws_url}")
        print(f"[TELNYX] Headers: {self.headers}")

        ssl_context = ssl.create_default_context()

        # Add retry logic for better reliability
        max_retries = 3
        for attempt in range(max_retries):
            try:
                async with websockets.connect(
                    ws_url,
                    additional_headers=self.headers,
                    ssl=ssl_context,
                    ping_timeout=30,  # Increased timeout
                    close_timeout=15,
                    max_size=None,  # Remove size limit for large audio streams
                ) as websocket:
                    print(f"[TELNYX] WebSocket connected successfully (attempt {attempt + 1})")

                    # Send initialization frame (space character)
                    init_msg = json.dumps({"text": " "})
                    print(f"[TELNYX REQUEST] Sending init: {init_msg}")
                    await websocket.send(init_msg)

                    # Send text to synthesize
                    text_msg = json.dumps({"text": text})
                    print(f"[TELNYX REQUEST] Sending text: {text_msg}")
                    await websocket.send(text_msg)

                    # Send stop signal
                    stop_msg = json.dumps({"text": ""})
                    print(f"[TELNYX REQUEST] Sending stop: {stop_msg}")
                    await websocket.send(stop_msg)

                    # Receive audio frames
                    message_count = 0
                    init_text_received = False

                    try:
                        async for message in websocket:
                            message_count += 1
                            print(f"[TELNYX] Streaming message #{message_count}: {type(message)} - {len(message) if hasattr(message, '__len__') else 'N/A'}")

                            if isinstance(message, bytes):
                                # Direct binary audio data
                                print(f"[TELNYX] Streaming binary audio: {len(message)} bytes")
                                yield message
                            else:
                                try:
                                    # Parse JSON response
                                    data = json.loads(message)
                                    print(f"[TELNYX RESPONSE] Message #{message_count}: {json.dumps(data, indent=2) if len(str(data)) < 500 else f'Large response ({len(str(data))} chars)'})")

                                    if isinstance(data, dict) and 'audio' in data and data['audio'] is not None:
                                        # Check if this is related to the init message by looking at text content
                                        message_text = data.get('text', '') or ''

                                        if not init_text_received and (message_text == ' ' or message_text == '' or len(message_text.strip()) == 0):
                                            # This is likely init audio - skip it
                                            print(f"[TELNYX] Skipping init audio chunk: {len(base64.b64decode(data['audio']))} bytes")
                                            init_text_received = True
                                        else:
                                            # This is actual content audio - yield it
                                            audio_data = base64.b64decode(data['audio'])
                                            print(f"[TELNYX] Streaming audio chunk: {len(audio_data)} bytes")
                                            yield audio_data

                                    # Check for final message
                                    if isinstance(data, dict) and data.get('isFinal'):
                                        print(f"[TELNYX] Stream complete")
                                        break
                                except Exception as e:
                                    print(f"[TELNYX] Failed to parse message: {e}")
                                    continue

                    except Exception as e:
                        print(f"[TELNYX] Stream ended: {e}")
                        pass

                    return  # Success, exit retry loop

            except Exception as e:
                print(f"[TELNYX] WebSocket connection attempt {attempt + 1} failed: {e}")
                if attempt == max_retries - 1:
                    raise  # Re-raise on final attempt
                await asyncio.sleep(2)  # Wait before retry

    async def text_to_speech(
        self,
        text: str,
        output_file: Optional[str] = None,
        voice_id: str = "Telnyx.NaturalHD.astra",
        provider: str = "telnyx"
    ) -> Optional[bytes]:
        audio_chunks = []

        async for chunk in self.connect_and_stream(text, voice_id, provider):
            audio_chunks.append(chunk)

        if not audio_chunks:
            return None

        complete_audio = b"".join(audio_chunks)

        if output_file:
            with open(output_file, "wb") as f:
                f.write(complete_audio)
            print(f"Audio saved to {output_file}")

        return complete_audio

    async def connect_and_stream_with_debug(
        self,
        text: str,
        voice_id: str = "Telnyx.NaturalHD.astra",
        provider: str = "telnyx",
        speed: float = 0.75
    ) -> AsyncGenerator[tuple[bytes, dict], None]:
        ws_url = f"{self.base_ws_url}?voice={voice_id}&speed={speed}"
        debug_info = {
            'timestamp': datetime.now().isoformat(),
            'type': 'connection',
            'message': f"Connecting to Telnyx WebSocket: {ws_url}",
            'data': {'url': ws_url, 'headers': self.headers}
        }

        print(f"[DEBUG] {debug_info['message']}")

        ssl_context = ssl.create_default_context()
        async with websockets.connect(
            ws_url,
            additional_headers=self.headers,
            ssl=ssl_context,
            ping_timeout=30,  # Increased timeout
            close_timeout=15,
            max_size=None,  # Remove size limit for large audio streams
        ) as websocket:

            # Send initialization frame (space character)
            init_msg = json.dumps({"text": " "})
            debug_info = {
                'timestamp': datetime.now().isoformat(),
                'type': 'request',
                'message': "Sending initialization frame",
                'data': json.loads(init_msg)
            }
            print(f"[DEBUG] Sending init: {init_msg}")
            await websocket.send(init_msg)
            yield b'', debug_info

            # Send text to synthesize
            text_msg = json.dumps({"text": text})
            debug_info = {
                'timestamp': datetime.now().isoformat(),
                'type': 'request',
                'message': "Sending text for synthesis",
                'data': json.loads(text_msg)
            }
            print(f"[DEBUG] Sending text: {text_msg}")
            await websocket.send(text_msg)
            yield b'', debug_info

            # Send stop signal
            stop_msg = json.dumps({"text": ""})
            debug_info = {
                'timestamp': datetime.now().isoformat(),
                'type': 'request',
                'message': "Sending stop signal",
                'data': json.loads(stop_msg)
            }
            print(f"[DEBUG] Sending stop: {stop_msg}")
            await websocket.send(stop_msg)
            yield b'', debug_info

            # Receive audio frames
            message_count = 0
            init_text_received = False

            try:
                async for message in websocket:
                    message_count += 1

                    if isinstance(message, bytes):
                        # Direct binary audio data
                        debug_info = {
                            'timestamp': datetime.now().isoformat(),
                            'type': 'response',
                            'message': f"Received binary audio chunk #{message_count}",
                            'data': {'size_bytes': len(message), 'type': 'binary'}
                        }
                        print(f"[DEBUG] Streaming binary audio: {len(message)} bytes")
                        yield message, debug_info
                    else:
                        try:
                            # Parse JSON response
                            data = json.loads(message)
                            debug_info = {
                                'timestamp': datetime.now().isoformat(),
                                'type': 'response',
                                'message': f"Received JSON message #{message_count}",
                                'data': {k: v if k != 'audio' else f"[{len(v)} chars base64]" if v else None for k, v in data.items()}
                            }

                            if isinstance(data, dict) and 'audio' in data and data['audio'] is not None:
                                # Check if this is related to the init message by looking at text content
                                message_text = data.get('text', '') or ''

                                if not init_text_received and (message_text == ' ' or message_text == '' or len(message_text.strip()) == 0):
                                    # This is likely init audio - skip it
                                    debug_info['message'] += " (SKIPPING - init audio)"
                                    print(f"[DEBUG] Skipping init audio chunk: {len(base64.b64decode(data['audio']))} bytes")
                                    init_text_received = True
                                    yield b'', debug_info
                                else:
                                    # This is actual content audio - yield it
                                    audio_data = base64.b64decode(data['audio'])
                                    debug_info['message'] += f" (AUDIO - {len(audio_data)} bytes)"
                                    print(f"[DEBUG] Streaming audio chunk: {len(audio_data)} bytes")
                                    yield audio_data, debug_info
                            else:
                                yield b'', debug_info

                            # Check for final message
                            if isinstance(data, dict) and data.get('isFinal'):
                                debug_info = {
                                    'timestamp': datetime.now().isoformat(),
                                    'type': 'info',
                                    'message': "Stream completed (isFinal=True)",
                                    'data': data
                                }
                                print(f"[DEBUG] Stream complete")
                                yield b'', debug_info
                                break

                        except Exception as e:
                            debug_info = {
                                'timestamp': datetime.now().isoformat(),
                                'type': 'error',
                                'message': f"Failed to parse message: {e}",
                                'data': {'error': str(e), 'raw_message': str(message)[:200]}
                            }
                            print(f"[DEBUG] Failed to parse message: {e}")
                            yield b'', debug_info
                            continue

            except Exception as e:
                debug_info = {
                    'timestamp': datetime.now().isoformat(),
                    'type': 'error',
                    'message': f"Stream ended with error: {e}",
                    'data': {'error': str(e)}
                }
                print(f"[DEBUG] Stream ended: {e}")
                yield b'', debug_info