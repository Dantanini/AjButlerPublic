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
- Google Drive API credentials

### Local Setup

1. Clone the repository:
```bash
git clone <repository-url>
cd AjButler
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
  "webhook_url": "YOUR_WEBHOOK_URL",
  "admin_telegram_id": 123456789
}
```

**Key Configuration Variables:**

- `telegram_bot_token`: Your Telegram Bot API token (from BotFather)
- `channel_origin_apks_folder_id`: Google Drive folder ID containing original APK files
- `channel_apks_folder_id`: Google Drive folder for processed channel APKs
- `sec_origin_apks_folder_id`: Google Drive folder for APKs to be hardened
- `sec_apks_folder_id`: Google Drive folder for hardened APKs
- `java_8_path`: Path to Java 8 executable (required for APK signing)
- `admin_telegram_id`: Your Telegram user ID for admin commands

### Google Drive API Setup

1. Create a Google Cloud project and enable the Drive API
2. Create a service account and download the JSON credentials
3. Save the credentials as `Config/service_account.json`
4. Share the required Google Drive folders with the service account email

### `settings.yaml`

Configuration for Google Drive authentication. Update the path to your Google Drive certificate:

```yaml
client_config_backend: file
client_config_file: 'google_drive_certificate/client_secret.json'
save_credentials: True
save_credentials_backend: file
save_credentials_file: 'credentials.json'
get_refresh_token: True
oauth_scope:
  - https://www.googleapis.com/auth/drive.file
  - https://www.googleapis.com/auth/drive
```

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

Supported product names are configured in `apk_files` dictionary in `AjButler.py`. Each product can have multiple aliases (including localized names) mapping to a single canonical APK name.

**`/list`**
List all files in the bot's Google Drive with file sizes and statistics.

**`/delete <filename>`**
Delete a specific file from Google Drive.

**`/deleteall`**
Delete all files from Google Drive (use with caution).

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
├── sheller.py                       # APK hardening/shellering script
├── VasDolly.jar                     # Multi-channel packaging tool
├── requirements.txt                 # Python dependencies
├── Dockerfile                       # Docker configuration
├── settings.yaml                    # Google Drive auth configuration
├── .gitignore                       # Git ignore rules
├── Config/
│   ├── config.txt                   # Configuration file (not in repo)
│   ├── service_account.json         # Google service account credentials (not in repo)
│   └── client_secret.json           # Google OAuth credentials (not in repo)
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
- **Environment variables**: Consider using environment variables for sensitive configuration values instead of hardcoding them

### Performance

- The bot uses a task queue system to handle concurrent requests sequentially
- Large APK files may take time to process; queue position is communicated to users
- Task processing runs in separate threads to avoid blocking the bot

### Limitations

- Telegram single message has a 4096 character limit; split long parameter lists across multiple commands
- APK processing depends on available system resources and disk space
- Google Drive API rate limits apply

## Troubleshooting

### Common Issues

1. **"Java not found"**: Ensure Java 8+ is installed and the path is correctly configured in `config.txt`
2. **Google Drive authentication fails**: Verify service account credentials and folder sharing
3. **APK processing fails**: Check disk space and ensure original APK files exist in the configured folders
4. **Bot doesn't respond**: Verify the Telegram bot token is correct and bot is running

### Debug Mode

Enable detailed logging by running:
```bash
python AjButler.py
```

Console output will display operation details and error messages.

## License

[Specify your license here]

## Contributing

[Specify contribution guidelines if applicable]

## Support

For issues and questions, please refer to the project repository or contact the project maintainer.
