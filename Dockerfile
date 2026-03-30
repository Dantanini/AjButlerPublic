# 基於官方的 Python 3.9 映像
FROM python:3.9

# 設定工作目錄
WORKDIR /app

# 複製當前目錄內容到工作目錄中
COPY . .

# 安裝所需的 Python 套件
RUN pip install --no-cache-dir -r requirements.txt

# 安裝默認的 JDK
RUN apt-get update && apt-get install -y default-jdk

# 設置環境變量以指定 Java 家目錄
ENV JAVA_HOME /usr/lib/jvm/java-11-openjdk-amd64

# 設置運行應用程序的命令
CMD ["python", "AjButler.py"]
