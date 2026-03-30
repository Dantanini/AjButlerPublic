import os
import json
import telebot
import subprocess
import re
import shutil
import sys
import threading
import time
from datetime import datetime
from pydrive2.auth import GoogleAuth
from pydrive2.drive import GoogleDrive
from googleapiclient.discovery import build
from flask import Flask
from telebot import types
from oauth2client.service_account import ServiceAccountCredentials
from packaging import version  # 用於版本比較
from queue import Queue, Empty

# 讀取配置文件
with open('Config/config.txt') as config_file:
    config = json.load(config_file)

API_TOKEN = config['telegram_bot_token']
CHANNEL_ORIGIN_APKS_FOLDER_ID = config['channel_origin_apks_folder_id']
CHANNEL_APKS_FOLDER_ID = config['channel_apks_folder_id']
SEC_ORIGIN_APKS_FOLDER_ID = config['sec_origin_apks_folder_id']
SEC_APKS_FOLDER_ID = config['sec_apks_folder_id']
ADMIN_TELEGRAM_ID = config['admin_telegram_id']

bot = telebot.TeleBot(API_TOKEN)

# 定義固定的 APK 名稱（以下為示範用代號，實際部署時替換為真實產品名稱）
FIXED_APP_A_NAME = "app_alpha"
FIXED_APP_B_NAME = "app_beta"
FIXED_APP_C_NAME = "app_charlie"
FIXED_APP_D_NAME = "app_delta"
FIXED_APP_E_NAME = "app_echo"

# 定義多個名稱變體指向同一個 APK 文件，所有名稱都用小寫
# 支援中英文別名對應，方便使用者用不同方式指定產品
apk_files = {
    "app_alpha": FIXED_APP_A_NAME,
    "alpha": FIXED_APP_A_NAME,

    "app_beta": FIXED_APP_B_NAME,
    "beta": FIXED_APP_B_NAME,

    "app_charlie": FIXED_APP_C_NAME,
    "charlie": FIXED_APP_C_NAME,

    "app_delta": FIXED_APP_D_NAME,
    "delta": FIXED_APP_D_NAME,

    "app_echo": FIXED_APP_E_NAME,
    "echo": FIXED_APP_E_NAME,
    # 添加更多產品和對應的 APK 文件
}

# 任務佇列和鎖
task_queue = Queue()
is_executing_task = False
should_abort = False

def authenticate_google_drive():
    gauth = GoogleAuth()
    # 使用服务账号进行身份验证
    scope = ['https://www.googleapis.com/auth/drive']
    credentials = ServiceAccountCredentials.from_json_keyfile_name('Config/service_account.json', scope)
    gauth.credentials = credentials
    drive = GoogleDrive(gauth)
    return drive
    
def add_task_to_queue(task_func, message):
    # 檢查目前是否在執行任務
    global is_executing_task
    if is_executing_task:
        # 計算佇列中的排隊數
        position_in_queue = task_queue.qsize() + 1
        bot.reply_to(message, f"目前有其他任務執行中，已排入隊列第 {position_in_queue} 項，請稍後。")
    task_queue.put((task_func, message))
    # 若未有任務執行中，則開始處理任務
    if not is_executing_task:
        process_next_task()
        
def process_next_task():
    global is_executing_task
    if not task_queue.empty():
        is_executing_task = True
        task_func, message = task_queue.get()
        
        # 開啟新的執行緒處理任務，避免阻塞
        threading.Thread(target=execute_task, args=(task_func, message)).start()
    else:
        is_executing_task = False
        
def execute_task(task_func, message):
    try:
        task_func(message)  # 執行具體任務
    finally:
        process_next_task()  # 任務完成後處理下一個
    
def get_apk_file_id(drive, apk_filename, folder_id):
    print(f"搜尋檔案: {apk_filename}.apk 在資料夾 {folder_id} 中")  # 新增日誌
    file_list = drive.ListFile({'q': f"'{folder_id}' in parents and title='{apk_filename}.apk' and trashed=false"}).GetList()
    if not file_list:
        print(f"未找到檔案 '{apk_filename}.apk'")  # 新增錯誤日誌
        raise Exception(f"資料夾中未找到文件 '{apk_filename}.apk'")
    print(f"找到檔案 '{apk_filename}.apk'，ID為 {file_list[0]['id']}")  # 新增成功日誌
    return file_list[0]['id']

def create_channel_folder_if_not_exists(drive, folder_name):
    # 查找 ChannelApks 資料夾中的子資料夾
    folder_list = drive.ListFile({'q': f"'{CHANNEL_APKS_FOLDER_ID}' in parents and title='{folder_name}' and mimeType='application/vnd.google-apps.folder' and trashed=false"}).GetList()
    if not folder_list:
        # 創建子資料夾
        folder_metadata = {
            'title': folder_name,
            'mimeType': 'application/vnd.google-apps.folder',
            'parents': [{'id': CHANNEL_APKS_FOLDER_ID}]
        }
        folder = drive.CreateFile(folder_metadata)
        folder.Upload()
        return folder['id']
    return folder_list[0]['id']

def download_apk_from_google_drive(drive, file_id, destination):
    if os.path.exists(destination):
        os.remove(destination)  # 刪除已有的文件
    gfile = drive.CreateFile({'id': file_id})
    gfile.GetContentFile(destination)

def generate_channels(local_apk_path, channels, apk_fixed_name):
    # 創建 channel.txt 文件
    with open('channel.txt', 'w') as f:
        for channel in channels:
            f.write(f'{channel}\n')

    # 使用 VasDolly 進行多渠道打包
    result = subprocess.run([
        'java', '-jar', 'VasDolly.jar', 'put',
        '-c', 'channel.txt',
        local_apk_path,
        'ChannelApks'
    ], capture_output=True, text=True)

    print(result.stdout)
    print(result.stderr)

    if result.returncode != 0:
        raise Exception("VasDolly 執行失敗")

    # 檢查輸出目錄中的文件並重命名以符合要求
    output_dir = 'ChannelApks'
    for channel in channels:
        generated_apk_name = f'{channel}-{apk_fixed_name}.apk'
        new_apk_name = generate_apk_name(apk_fixed_name, channel)
        
        original_apk_path = os.path.join(output_dir, generated_apk_name)
        new_apk_path = os.path.join(output_dir, new_apk_name)
        
        if os.path.exists(original_apk_path):
            if os.path.exists(new_apk_path):
                os.remove(new_apk_path)  # 刪除已有的文件
            os.rename(original_apk_path, new_apk_path)
        else:
            print(f"未找到生成的 APK 文件：{original_apk_path}")
            raise Exception(f"未找到生成的 APK 文件：{original_apk_path}")

def process_sec_apk(apk_fixed_name, message):
    drive = authenticate_google_drive()
    try:
        # 下載原始 APK 文件
        file_id = get_apk_file_id(drive, apk_fixed_name, SEC_ORIGIN_APKS_FOLDER_ID)
        downloaded_apk_path = f"{apk_fixed_name}.apk"
        download_apk_from_google_drive(drive, file_id, downloaded_apk_path)

        # 執行加固
        subprocess.run(['python', 'sheller.py', '-f', downloaded_apk_path], check=True)

        # 準備加固後的 APK 壓縮並上傳
        secured_apk_path = f"{apk_fixed_name}_sec.apk"
        
        # 檢查加固後檔案是否存在
        if not os.path.exists(secured_apk_path):
            raise FileNotFoundError(f"加固後檔案不存在: {secured_apk_path}")
            
         # 傳送加固後的 APK 檔案給用戶
        with open(secured_apk_path, 'rb') as file:
            bot.send_document(message.chat.id, file)

        # 傳送完成訊息
        bot.reply_to(message, f"{apk_fixed_name}_sec.apk 加固完成，已傳送給您！")

        # 將加固的 APK 壓縮成 ZIP
        #zip_path = f"{apk_fixed_name}_sec.zip"
        #shutil.make_archive(zip_path.replace(".zip", ""), 'zip', root_dir=".", base_dir=secured_apk_path)

        # 上傳壓縮後的 ZIP 檔案至 Google Drive
        #file_link = upload_file_to_folder(drive, zip_path, SEC_APKS_FOLDER_ID)

        # 傳送下載連結給使用者
        #bot.reply_to(message, f"加固完成！\n下載連結: {file_link}")
        
    except Exception as e:
        bot.reply_to(message, f"加固失敗：{str(e)}")

def generate_apk_name(product_name, channel):
    """
    根據產品名稱與渠道生成 APK 檔名。
    不同產品可能有不同的命名規則，依需求自訂。
    """
    # 範例：部分產品用 channel_product 格式，部分用 product_channel 格式
    return f"{channel}_{product_name}.apk"

def zip_channel_apks(output_dir, zip_path):
    shutil.make_archive(zip_path, 'zip', output_dir)

def clean_local_files(files):
    for file in files:
        if os.path.exists(file):
            os.remove(file)
    
def upload_file_to_folder(drive, file_path, destination_folder_id):
    # 設定檔案名稱與 MIME 類型
    file_name = os.path.basename(file_path)
    new_file = drive.CreateFile({
        'title': file_name,
        'parents': [{'id': destination_folder_id}]
    })
    
    # 設定檔案內容與上傳
    new_file.SetContentFile(file_path)
    new_file.Upload()

    # 設定分享權限
    drive_service = build('drive', 'v3', credentials=drive.auth.credentials)
    permission = {'type': 'anyone', 'role': 'reader'}
    drive_service.permissions().create(fileId=new_file['id'], body=permission).execute()
    
    # 生成分享連結
    shareable_link = f"https://drive.google.com/file/d/{new_file['id']}/view?usp=sharing"
    return shareable_link
            
@bot.message_handler(commands=['start'])
def send_welcome(message):
    introduction = (
        "主人，我是你的安卓影武者，請按照下列格式對我下達指令!\n\n"
        "/package\n"
        "主人，這個指令可以幫你根據指定的產品名稱、版本和渠道，打包出多渠道的 APK 並給你下載連結！\n"
        "格式如下：\n"
        "/package [專案名稱]\n"
        "version:[產品版本]  //若無則會使用最新版\n"
        "channel: [參數名稱，請用 , 隔開不同參數]\n"
        "例如：\n"
        "/package app_beta version:1.2.3 channel: 5566, 9527, 48763\n"
        "或者你也可以這樣：\n"
        "/package app_beta channel: 5566, 9527\n"
        "（沒給版本時，會自動幫你用最高版號的最新版來包版，請特別注意！）\n"
        "⚠️ 注意：Telegram 單則訊息有 4096 字元限制，參數太多時請分批打包～\n\n"
        "**注意，要包版之前，請先確認 OriginApks 資料夾有放入對應的原始 Apk 檔**\n\n"
        "/list\n"
        "主人，這個指令可以幫你列出機器人帳號雲端硬碟裡所有檔案的名稱和大小，還會告訴你總共有幾個檔案、總共佔了多少空間喔！\n\n"
        "/delete [檔案名稱]\n"
        "主人，這個指令可以幫你刪除指定名稱的檔案。\n例如：\n"
        "/delete app_beta_1.2.3_apks.zip\n\n"
        "/deleteall\n"
        "主人，這個指令會把機器人帳號雲端硬碟裡的所有檔案通通刪掉！請小心使用喔～\n\n"
        "/adminhelp\n"
        "管理員專用指令，僅限管理員可用，顯示所有管理員相關指令說明。\n"
    )
    bot.reply_to(message, introduction)

@bot.message_handler(commands=['help'])
def send_help(message):
    send_welcome(message)

@bot.message_handler(commands=['package'])
def handle_package_command(message):
    if len(message.text.split()) == 1:
        send_welcome(message)
    else:
        add_task_to_queue(process_message, message)  # 新增至佇列

@bot.message_handler(commands=['adminhelp'])
def handle_adminhelp(message):
    if message.from_user.id != ADMIN_TELEGRAM_ID:
        return
    admin_help = (
        "【管理員專用指令說明】\n\n"
        "/broadcast [訊息內容]\n"
        "對所有互動過的用戶群發訊息。\n\n"
        "/sayto [chat_id] [訊息內容]\n"
        "對指定 chat_id 的用戶發送訊息。\n\n"
        "/listchats\n"
        "列出所有互動過的用戶 chat_id、用戶名與姓名。\n\n"
        "/reset [force]\n"
        "清空所有任務佇列並通知用戶。加 force 會強制重啟 bot（需外部監控自動重啟）。\n\n"
        "/adminhelp\n"
        "顯示本說明。\n"
    )
    bot.reply_to(message, admin_help)

@bot.message_handler(commands=['reset'])
def handle_reset(message):
    global is_executing_task, should_abort
    if message.from_user.id != ADMIN_TELEGRAM_ID:
        return
    # 清空佇列並通知用戶
    aborted_users = []
    try:
        while True:
            task_func, msg = task_queue.get_nowait()
            aborted_users.append(msg)
    except Empty:
        pass
    except Exception:
        pass
    for msg in aborted_users:
        try:
            bot.reply_to(msg, "主人，很抱歉，您的任務已被管理員中斷，請重新下單。")
        except Exception as e:
            print(f"通知 {msg.chat.id} 失敗: {e}")
    should_abort = True
    is_executing_task = False
    if message.text.strip() == '/reset force':
        bot.reply_to(message, "機器人即將於 15 秒後關閉！")
        time.sleep(15)
        os._exit(0)
    else:
        bot.reply_to(message, "所有任務已中斷，佇列已清空，機器人已回到初始狀態。")

def process_message(message):
    text = message.text.strip()

    # 使用正則表達式分割參數，允許空格或換行分隔
    parts = re.split(r'\s+', text)

    # 基本檢查是否提供足夠的參數
    if len(parts) < 2:
        bot.reply_to(message, '主人! 請提供正確的指令格式:\n/package [產品名稱] version:[版本] channel:[渠道參數]')
        return

    product_name = parts[1].strip().lower()
    version_input = None
    channel_params = []

    # 正則模式匹配版本號與渠道參數
    version_pattern = r'version\s*:\s*([\d.]+)'
    channel_pattern = r'channel\s*:\s*([\w\W]+)'

    version_match = re.search(version_pattern, text, re.IGNORECASE)
    channel_match = re.search(channel_pattern, text, re.IGNORECASE)

    # 確認是否有版本號
    if version_match:
        version_input = version_match.group(1).strip()

    if channel_match:
        params_text = channel_match.group(1)
        channel_params = [param.strip() for param in re.split(r'[,\n]+', params_text) if param.strip()]

    # 防止沒有提供渠道參數
    if not channel_params:
        bot.reply_to(message, '主人! 請提供有效的渠道參數 (使用逗號或換行分隔)')
        return

    # 獲取產品名稱的固定對應名稱
    apk_fixed_name = apk_files.get(product_name)
    if not apk_fixed_name:
        bot.reply_to(message, '主人! 未找到該產品的 APK 文件。請確認產品名稱無誤。')
        return

    # 處理版本號，當未提供時選取最新版本
    if not version_input:
        version_input = find_latest_version(apk_fixed_name)
        if not version_input:
            bot.reply_to(message, '主人! 未找到可用的版本。')
            return

    # 構建 APK 檔案名稱
    apk_filename = f"{apk_fixed_name}_{version_input}"

    try:
        # Google Drive 驗證及下載文件
        drive = authenticate_google_drive()
        file_id = get_apk_file_id(drive, apk_filename, CHANNEL_ORIGIN_APKS_FOLDER_ID)
        folder_id = create_channel_folder_if_not_exists(drive, f"{apk_fixed_name}_apks")
        
        
        # 回覆使用者訊息，告知正在生成多渠道 APK
        bot.reply_to(message, f"產品名稱: {product_name}\n版本: {version_input}\n正在為您生成多渠道 APK...")

        # 下載原始 APK 文件
        download_apk_from_google_drive(drive, file_id, apk_filename)
       
        # **移除版本資訊並重命名為 [產品名稱].apk 格式**
        simplified_apk_filename = f"{apk_fixed_name}.apk"
        if os.path.exists(simplified_apk_filename):
            os.remove(simplified_apk_filename)  # 刪除已有的檔案，避免命名衝突
        os.rename(apk_filename, simplified_apk_filename)

        # 先清空 ChannelApks 目錄，確保乾淨
        clear_directory('ChannelApks')

        # 生成多渠道 APK
        generate_channels(simplified_apk_filename, channel_params, apk_fixed_name)

        # 壓縮並上傳
        timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
        zip_path = f"{apk_fixed_name}_{version_input}_{timestamp}_apks.zip"
        zip_channel_apks('ChannelApks', zip_path.replace(".zip", ""))

        file_link = upload_file_to_folder(drive, zip_path, folder_id)
        clean_local_files([simplified_apk_filename, zip_path])
        for channel in channel_params:
            clean_local_files([f"ChannelApks/{generate_apk_name(apk_fixed_name, channel)}"])

        # 處理回覆訊息的渠道參數顯示，避免過長
        if len(channel_params) > 10:
            channel_display = ', '.join(channel_params[:10]) + f" ...等 {len(channel_params)} 個參數"
        else:
            channel_display = ', '.join(channel_params)

        bot.reply_to(
            message,
            f"產品名稱: {product_name}\n版本: {version_input}\n渠道參數: {channel_display}\n"
            f"多渠道版本已生成並打包。\n下載連結: {file_link}"
        )
    except Exception as e:
        error_msg = str(e)
        bot.reply_to(message, f"主人! 處理時出錯：{error_msg}，請聯絡開發者吧~")

def find_latest_version(apk_fixed_name):
    """
    從 Google Drive 中尋找給定產品名稱的最新版本。
    
    參數:
        apk_fixed_name (str): 固定產品名稱。
    
    返回:
        str: 最新版本號，或 None 如果未找到。
    """
    drive = authenticate_google_drive()
    try:
        # 獲取所有相關的 APK 文件並提取版本號
        files = drive.ListFile({'q': f"'{CHANNEL_ORIGIN_APKS_FOLDER_ID}' in parents and trashed=false"}).GetList()
        versions = []
        for file in files:
            match = re.match(rf"{apk_fixed_name}_(\d+(\.\d+)+)\.apk", file['title'])
            if match:
                versions.append(version.parse(match.group(1)))

        # 返回最高版本號
        return str(max(versions)) if versions else None
    except Exception as e:
        print(f"無法獲取版本號: {str(e)}")
        return None
        
@bot.message_handler(commands=['sec'])
def handle_sec_command(message):
    add_task_to_queue(process_sec_task, message) 

def process_sec_task(message):
    product_name = message.text.split(maxsplit=1)[1].strip().lower()
    apk_fixed_name = apk_files.get(product_name)
    if apk_fixed_name:
        bot.reply_to(message, f"已接收到產品名稱 {product_name}，開始處理加固...")
        try:
            # 調用加固處理函數
            process_sec_apk(apk_fixed_name, message)
        except Exception as e:
            bot.reply_to(message, f"加固失敗：{str(e)}")
    else:
        bot.reply_to(message, "未找到對應的 APK 文件，請確認產品名稱")
        
@bot.message_handler(commands=['list'])
def handle_list_command(message):
    """
    列出機器人帳號擁有的所有 Google Drive 檔案名稱、大小、總檔案數量和總大小。
    """
    try:
        drive = authenticate_google_drive()
        
        # 查詢機器人帳號擁有的檔案（不在垃圾桶）
        file_list = drive.ListFile({'q': "'me' in owners and trashed=false"}).GetList()
        
        # 初始化總檔案數量和大小
        total_files = len(file_list)
        total_size = 0
        
        # 構建回覆訊息
        file_info = []
        for file in file_list:
            file_name = file['title']
            file_size = int(file.get('fileSize', 0))
            total_size += file_size
            file_info.append(f"{file_name} - {file_size / (1024*1024):.2f} MB")
        
        # 轉換總大小為 MB
        total_size_mb = total_size / (1024 * 1024)
        
        # 組合訊息
        response_message = f"檔案數量: {total_files}\n總大小: {total_size_mb:.2f} MB\n\n" + "\n".join(file_info)
        
        # 回覆訊息
        bot.reply_to(message, response_message)
        
    except Exception as e:
        bot.reply_to(message, f"檢索檔案時出現錯誤：{str(e)}")
        
@bot.message_handler(commands=['delete'])
def handle_delete_command(message):
    """
    刪除機器人帳號擁有的指定名稱檔案。
    """
    try:
        # 確認有提供檔案名稱
        command_parts = message.text.split(maxsplit=1)
        if len(command_parts) < 2:
            bot.reply_to(message, "請提供要刪除的檔案名稱，例如 /delete 檔案名稱")
            return

        file_name = command_parts[1].strip()
        drive = authenticate_google_drive()
        
        # 查找符合條件的檔案
        file_list = drive.ListFile({'q': f"'me' in owners and title='{file_name}' and trashed=false"}).GetList()

        if not file_list:
            bot.reply_to(message, f"找不到名稱為 '{file_name}' 的檔案。")
            return
        
        # 刪除所有符合名稱的檔案
        for file in file_list:
            file.Delete()
        
        bot.reply_to(message, f"檔案 '{file_name}' 已成功刪除。")

    except Exception as e:
        bot.reply_to(message, f"刪除檔案時出現錯誤：{str(e)}")

@bot.message_handler(commands=['deleteall'])
def handle_deleteall_command(message):
    """
    刪除機器人帳號擁有的所有檔案。
    """
    try:
        drive = authenticate_google_drive()
        
        # 查找所有機器人帳號擁有的檔案
        file_list = drive.ListFile({'q': "'me' in owners and trashed=false"}).GetList()

        if not file_list:
            bot.reply_to(message, "沒有檔案可刪除。")
            return

        # 刪除所有檔案
        for file in file_list:
            file.Delete()
        
        bot.reply_to(message, "所有檔案已成功刪除。")

    except Exception as e:
        bot.reply_to(message, f"刪除所有檔案時出現錯誤：{str(e)}")

@bot.message_handler(commands=['myid'])
def handle_myid(message):
    bot.reply_to(message, f"您的 Telegram ID 是：{message.from_user.id}")

@bot.message_handler(commands=['broadcast'])
def handle_broadcast(message):
    if message.from_user.id != ADMIN_TELEGRAM_ID:
        bot.reply_to(message, "只有管理員可以使用這個指令喔！")
        return
    try:
        if not os.path.exists('chats.json'):
            bot.reply_to(message, '目前沒有任何用戶紀錄。')
            return
        with open('chats.json', 'r', encoding='utf-8') as f:
            chats = json.load(f)
        success_list = []
        fail_list = []
        content = message.text.replace('/broadcast', '').strip()
        if not content:
            bot.reply_to(message, '請在 /broadcast 後面輸入要通知的內容。')
            return
        for chat in chats:
            try:
                bot.send_message(chat['chat_id'], content)
                success_list.append(chat)
            except Exception as e:
                print(f"推播到 {chat} 失敗: {e}")
                fail_list.append((chat, str(e)))
        msg = f'已通知所有用戶！成功 {len(success_list)} 人，失敗 {len(fail_list)} 人。\n'
        if fail_list:
            msg += '失敗名單：\n'
            for chat, err in fail_list:
                msg += f"ID: {chat['chat_id']}, 用戶名: @{chat['username']}, 姓名: {chat['first_name']} {chat['last_name']}，錯誤: {err}\n"
        bot.reply_to(message, msg[:4000])
    except Exception as e:
        bot.reply_to(message, f'通知失敗：{e}')

def save_chat_info(message):
    chat_id = message.chat.id
    info = {
        "chat_id": chat_id,
        "username": getattr(message.from_user, 'username', ''),
        "first_name": getattr(message.from_user, 'first_name', ''),
        "last_name": getattr(message.from_user, 'last_name', '')
    }
    try:
        if os.path.exists('chats.json'):
            with open('chats.json', 'r') as f:
                chats = json.load(f)
        else:
            chats = []
    except Exception:
        chats = []
    for c in chats:
        if c['chat_id'] == chat_id:
            c.update(info)
            break
    else:
        chats.append(info)
    with open('chats.json', 'w', encoding='utf-8') as f:
        json.dump(chats, f, ensure_ascii=False, indent=2)

@bot.message_handler(commands=['listchats'])
def handle_listchats(message):
    if message.from_user.id != ADMIN_TELEGRAM_ID:
        return
    try:
        if not os.path.exists('chats.json'):
            bot.reply_to(message, '目前沒有任何用戶紀錄。')
            return
        with open('chats.json', 'r', encoding='utf-8') as f:
            chats = json.load(f)
        if not chats:
            bot.reply_to(message, '目前沒有任何用戶紀錄。')
            return
        msg = "已知用戶列表：\n"
        for c in chats:
            msg += f"ID: {c['chat_id']}, 用戶名: @{c['username']}, 姓名: {c['first_name']} {c['last_name']}\n"
        # 避免訊息過長，分段回覆
        for i in range(0, len(msg), 3500):
            bot.reply_to(message, msg[i:i+3500])
    except Exception as e:
        bot.reply_to(message, f"讀取失敗：{e}")

@bot.message_handler(commands=['sayto'])
def handle_sayto(message):
    if message.from_user.id != ADMIN_TELEGRAM_ID:
        return
    try:
        print(f"收到 /sayto 指令，raw text: {message.text}")
        parts = message.text.split(maxsplit=2)
        print(f"分割後 parts: {parts}")
        if len(parts) < 3:
            bot.reply_to(message, "請用格式：/sayto [chat_id] [訊息內容]")
            return
        target_id = int(parts[1])
        content = parts[2]
        print(f"目標 chat_id: {target_id}, 發送內容: {content}")
        # 查找用戶資訊
        user_info = None
        if os.path.exists('chats.json'):
            with open('chats.json', 'r', encoding='utf-8') as f:
                chats = json.load(f)
            for chat in chats:
                if chat['chat_id'] == target_id:
                    user_info = chat
                    break
        bot.send_message(target_id, content)
        if user_info:
            user_str = f"ID: {user_info['chat_id']}, 用戶名: @{user_info['username']}, 姓名: {user_info['first_name']} {user_info['last_name']}"
        else:
            user_str = f"ID: {target_id}"
        bot.reply_to(message, f"已發送訊息給 {user_str}。")
    except Exception as e:
        print(f"/sayto 發送失敗: {e}")
        bot.reply_to(message, f"發送失敗：{e}")

@bot.message_handler(content_types=['text'])
def handle_text_message(message):
    save_chat_info(message)
    if message.chat.type == 'private':
        if message.text.startswith('/package'):
            handle_package_command(message)
        else:
            bot.reply_to(message, "主人! 請使用正確的命令格式哦!\n或是使用 /help 查看所有指令。")
    elif message.chat.type in ['group', 'supergroup']:
        if message.text.startswith('/package'):
            handle_package_command(message)

def delete_old_files(dry_run=False):
    """
    刪除機器人帳號上傳的 7 天以上的非資料夾檔案。
    每 7 天執行一次。
    """
    drive = authenticate_google_drive()
    while True:
        try:
            print(f"[{datetime.now()}] 開始檢查過期檔案...")

            # 取得機器人帳號擁有的檔案
            file_list = drive.ListFile({'q': "'me' in owners and trashed=false"}).GetList()

            # 計算當前時間
            now = datetime.now()
            deleted_files = []

            for file in file_list:
                # 檢查是否為資料夾
                if file['mimeType'] == 'application/vnd.google-apps.folder':
                    print(f"跳過資料夾: {file['title']}")
                    continue
                
                # 檔案的建立時間
                try:
                    created_time = datetime.strptime(file['createdDate'], '%Y-%m-%dT%H:%M:%S.%fZ')
                except ValueError as ve:
                    print(f"日期解析失敗: {file['createdDate']}，錯誤: {str(ve)}")
                    continue

                # 計算檔案存在的天數
                file_age_days = (now - created_time).days

                # 列印檔案資訊
                print(f"檔案: {file['title']} (建立於: {created_time}, 存在天數: {file_age_days})")

                # 如果檔案已經超過 7 天，則刪除
                if file_age_days > 7:
                    print(f"將刪除過期檔案: {file['title']} (存在天數: {file_age_days})")
                    if not dry_run:  # 如果是正式模式才執行刪除
                        print(f"正在刪除檔案: {file['title']}")
                        file.Delete()
                        print(f"檔案已刪除: {file['title']}")
                    deleted_files.append(file['title'])

            if not deleted_files:
                print(f"[{datetime.now()}] 無過期檔案需要刪除。")
            else:
                print(f"[{datetime.now()}] 已刪除以下檔案: {', '.join(deleted_files)}")

        except Exception as e:
            print(f"[{datetime.now()}] 刪除過期檔案時發生錯誤: {str(e)}")

        # 每 6 小時檢查一次
        time.sleep(6 * 60 * 60)  # 1 天（單位為秒）

def clear_directory(path):
    """
    清空指定資料夾內所有檔案與子資料夾。
    """
    if os.path.exists(path):
        for filename in os.listdir(path):
            file_path = os.path.join(path, filename)
            try:
                if os.path.isfile(file_path) or os.path.islink(file_path):
                    os.remove(file_path)
                elif os.path.isdir(file_path):
                    shutil.rmtree(file_path)
            except Exception as e:
                print(f"清除 {file_path} 時發生錯誤: {e}")

app = Flask(__name__)

@app.route('/')
def home():
    return "Bot is running!"

def signal_handler(sig, frame):
    print('You pressed Ctrl+C!')
    sys.exit(0)
    
if __name__ == '__main__':
    # 啟動刪除過期檔案的執行緒
    threading.Thread(target=delete_old_files, daemon=True).start()

    # 啟動機器人
    bot.infinity_polling(interval=10, timeout=600)
