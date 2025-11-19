FROM debian:12

RUN dpkg --add-architecture i386 && apt-get update && \
    apt-get install -y wine wine32 wine64 wget unzip xvfb

WORKDIR /opt

RUN wget https://www.python.org/ftp/python/3.12.0/python-3.12.0-amd64.exe
RUN wine python-3.12.0-amd64.exe /quiet InstallAllUsers=1 PrependPath=1

ENV WINEPREFIX=/root/.wine
ENV WINEPATH="C:\\Python312;C:\\Python312\\Scripts"

RUN wine python -m pip install --upgrade pip

COPY requirements.txt .
RUN wine pip install -r requirements.txt

COPY . /app
WORKDIR /app

RUN xvfb-run -a wine64 pyinstaller --onefile --windowed importador.py

CMD ["bash"]
