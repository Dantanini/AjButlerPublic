# AjButler - Android APK Automation Bot

AjButler is a Telegram-based automation bot for managing and processing Android APK files. It provides functionality for multi-channel APK packaging, APK security hardening, and cloud storage integration through Google Drive.

## Features

- **Multi-Channel APK Packaging**: Package APKs with multiple channel identifiers using VasDolly
- **APK Hardening**: Apply security protection to APKs using a custom shell application
- **Google Drive Integration**: Seamless integration with Google Drive for APK storage and distribution
- **Telegram Bot Interface**: Easy-to-use bot commands for managing APK operations
- **Task Queuing**: Automatic task queue management to handle concurrent requests
- **Version Management**: Support for specific version selection or automatic latest version detection
- **Admin Controls**: Administrative commands for system management and user communication
- **Auto Cleanup**: Automatically deletes uploaded files older than 7 days (checked every 6 hours)

## Tech Stack

- **Language**: Python 3.9+
- **Bot Framework**: pyTelegramBotAPI
- **Cloud Storage**: pydrive2, Google Drive API
- **Web Framework**: Flask
- **APK Tools**:
  - VasDolly (for multi-channel packaging)
  - Apktool (for APK decompilation/recompilation)
  - dx.jar, apksigner.jar (Android build tools)
  - Java 8+ required
- **Dependencies**: See `requirements.txt`

## Installation

### Prerequisites

- Python 3.9 or higher
- Java 8 or later (required for APK processing)
- Docker (optional, for containerized deployment)
- Google Drive API credentials (service account)

### Local Setup

1. Clone the repository:
```bash
git clone https://github.com/Dantanini/AjButlerPublic.git
cd AjButlerPublic
```

2. Install Python dependencies:
```bash
pip install -r requirements.txt
```

3. Configure the application (see Configuration section below)

4. Run the bot:
```bash
python AjButler.py
```

### Docker Deployment

Build and run using Docker:
```bash
docker build -t ajbutler .
docker run -v /path/to/config:/app/Config ajbutler
```

> **Note**: The `Config/` directory contains credentials and should be mounted as a volume, not baked into the image. See the `.dockerignore` section below.

## Configuration

The application requires configuration files in the `Config/` directory:

### `Config/config.txt`

Create a `Config/config.txt` file with the following JSON structure:

```json
{
  "telegram_bot_token": "YOUR_TELEGRAM_BOT_TOKEN",
  "channel_origin_apks_folder_id": "GOOGLE_DRIVE_SOURCE_FOLDER_ID",
  "channel_apks_folder_id": "GOOGLE_DRIVE_CHANNEL_APKS_FOLDER_ID",
  "sec_origin_apks_folder_id": "GOOGLE_DRIVE_SEC_SOURCE_FOLDER_ID",
  "sec_apks_folder_id": "GOOGLE_DRIVE_SEC_APKS_FOLDER_ID",
  "java_8_path": "/path/to/java8/bin/java",
  "admin_telegram_id": 123456789
}
```

**Key Configuration Variables:**

- `telegram_bot_token`: Your Telegram Bot API token (from BotFather)
- `channel_origin_apks_folder_id`: Google Drive folder ID containing original APK files
- `channel_apks_folder_id`: Google Drive folder for processed channel APKs
- `sec_origin_apks_folder_id`: Google Drive folder for APKs to be hardened
- `sec_apks_folder_id`: Google Drive folder for hardened APKs
- `java_8_path`: Path to Java 8 executable (required for APK signing and shell DEX compilation)
- `admin_telegram_id`: Your Telegram user ID for admin commands

### Google Drive API Setup

1. Create a Google Cloud project and enable the Drive API
2. Create a service account and download the JSON credentials
3. Save the credentials as `Config/service_account.json`
4. Share the required Google Drive folders with the service account email

## Usage

### Bot Commands

#### User Commands

**`/start` or `/help`**
Display the welcome message and available commands.

**`/package <product_name> [version:<version>] [channel:<channels>]`**

Package APKs with specified channels.

Examples:
```
/package app_beta version:1.2.3 channel: 5566, 9527, 48763
/package app_beta channel: 5566, 9527
```

When no version is specified, the bot automatically selects the latest version available in Google Drive.

Supported product names are configured in the `apk_files` dictionary in `AjButler.py`. Each product can have multiple aliases mapping to a single canonical APK name.

**`/sec <product_name>`**

Apply security hardening (shelling) to the specified product's APK. The bot downloads the original APK from Google Drive, runs the hardening process via `sheller.py`, and sends the hardened APK back to the user.

Example:
```
/sec app_beta
```

**`/list`**
List all files in the bot's Google Drive with file sizes and statistics.

**`/delete <filename>`**
Delete a specific file from Google Drive.

**`/deleteall`**
Delete all files from Google Drive (use with caution).

**`/myid`**
Display your Telegram user ID.

#### Admin Commands

**`/adminhelp`**
Display admin-specific commands.

**`/broadcast <message>`**
Send a message to all users who have interacted with the bot.

**`/sayto <chat_id> <message>`**
Send a message to a specific user.

**`/listchats`**
List all users who have interacted with the bot (chat ID, username, name).

**`/reset [force]`**
Clear all task queues and reset the bot. Use `force` to force restart (requires external monitoring).

## Project Structure

```
AjButler/
├── AjButler.py                      # Main bot application
├── sheller.py                       # APK hardening/shelling script
├── VasDolly.jar                     # Multi-channel packaging tool
├── requirements.txt                 # Python dependencies
├── Dockerfile                       # Docker configuration
├── .gitignore                       # Git ignore rules
├── .dockerignore                    # Docker build ignore rules
├── Config/
│   ├── config.txt                   # Configuration file (not in repo)
│   └── service_account.json         # Google service account credentials (not in repo)
├── tools/                           # Android build tools
│   ├── apktool_*.jar                # APK decompiler/compiler
│   ├── apksigner.jar                # APK signing tool
│   ├── android.jar                  # Android framework
│   ├── dx.jar                       # DEX compiler
│   └── aapt.exe                     # Android Asset Packaging Tool (Windows)
├── shellApplicationSourceCode/      # Shell app source for APK hardening
│   ├── java/                        # Java source code
│   ├── res/                         # Android resources
│   └── AndroidManifest.xml          # Android manifest
├── ChannelApks/                     # Generated channel APKs (temporary)
├── chats.json                       # User interaction records (auto-generated, not in repo)
└── README.md                        # This file
```

## Binary Files

This project includes the following JAR files for Android APK processing:

- **VasDolly.jar**: Multi-channel packaging tool for adding channel information to APKs
- **tools/apktool_2.5.0.jar** and **tools/apktool_2.9.3.jar**: APK decompilation and recompilation
- **tools/apksigner.jar**: APK signing and verification
- **tools/dx.jar**: DEX file compiler
- **tools/android.jar**: Android framework classes

These JAR files are necessary for the bot to function properly and should be included in the deployment.

## Important Notes

### Security Considerations

- **Never commit sensitive files**: Ensure `Config/config.txt`, `Config/service_account.json`, and credential files are not committed to version control
- **Protect your bot token**: Keep the Telegram bot token confidential
- **Secure Google credentials**: Store Google Drive credentials securely with appropriate file permissions
- **Keystore password**: The `signApk` function reads the keystore password from the `KEYSTORE_PASSWORD` environment variable — never hardcode it

### Auto Cleanup

The bot runs a background thread that checks every 6 hours for files uploaded more than 7 days ago and deletes them automatically. This applies to all non-folder files owned by the bot's service account. Keep this in mind when relying on Google Drive download links — they will expire.

### Performance

- The bot uses a task queue system to handle concurrent requests sequentially
- Large APK files may take time to process; queue position is communicated to users
- Task processing runs in separate threads to avoid blocking the bot

### Limitations

- Telegram single message has a 4096 character limit; split long parameter lists across multiple commands
- APK processing depends on available system resources and disk space
- Google Drive API rate limits apply
- `aapt.exe` in `tools/` is a Windows binary; on Linux/Docker, install `aapt` via Android SDK or replace accordingly

## Troubleshooting

### Common Issues

1. **"Java not found"**: Ensure Java 8+ is installed and the path is correctly configured in `config.txt`
2. **Google Drive authentication fails**: Verify service account credentials and folder sharing permissions
3. **APK processing fails**: Check disk space and ensure original APK files exist in the configured Google Drive folders
4. **Bot doesn't respond**: Verify the Telegram bot token is correct and the bot process is running
5. **Shell DEX compilation fails**: Ensure `java_8_path` in config points to a valid Java 8 `javac`/`java` binary
