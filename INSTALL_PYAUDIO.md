# Installing PyAudio on macOS

PyAudio is required for `LocalAudioTransport` to access your microphone. On macOS, it requires PortAudio to be installed first.

## Option 1: Using Homebrew (Recommended)

If you have Homebrew installed and proper permissions:

```bash
# Install PortAudio (required dependency)
brew install portaudio

# Then install PyAudio
uv sync
```

If you get permission errors, you may need to fix Homebrew permissions first:
```bash
sudo chown -R $(whoami) /opt/homebrew/Cellar
```

## Option 2: Manual Installation

If Homebrew doesn't work, you can install PortAudio manually:

1. **Install PortAudio using Homebrew** (if you have it):
   ```bash
   brew install portaudio
   ```

2. **Or download PortAudio manually**:
   - Download from: http://files.portaudio.com/download.html
   - Extract and compile:
     ```bash
     cd portaudio
     ./configure && make && sudo make install
     ```

3. **Install PyAudio**:
   ```bash
   pip3 install pyaudio
   ```

## Option 3: Use Alternative Transport

If PyAudio installation is problematic, you can use a different transport that doesn't require PyAudio:

- **WebRTC transport** (browser-based, no PyAudio needed)
- **Daily transport** (cloud-based, no PyAudio needed)

See `bot.py` for an example using WebRTC/Daily transports instead of LocalAudioTransport.

## Verify Installation

After installing, verify PyAudio works:

```python
python3 -c "import pyaudio; print('PyAudio installed successfully!')"
```

## Troubleshooting

- **"No module named pyaudio"**: PyAudio not installed or not in Python path
- **"portaudio.h not found"**: PortAudio not installed
- **Permission errors**: May need to use `sudo` or fix Homebrew permissions
