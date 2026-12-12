# Production 映像檔(docker-deployment)。
# 房間存在單一行程的記憶體裡,只能以單一 uvicorn 行程運作,不可多 worker 或多 replica。
# 基底與開發環境同為 Python 3.12;標籤會移動,所以釘 digest(升級時改這一行,見 README「更新相依套件」)
FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016

WORKDIR /app

# 相依依 lock 檔安裝:版本與 hash 固定,hash 不符就建置失敗
COPY requirements.lock ./
RUN pip install --no-cache-dir --require-hashes -r requirements.lock

COPY pyproject.toml ./
COPY src/ ./src/
COPY frontend/ ./frontend/
COPY data/ ./data/

# 必須是 editable 安裝:src/devil/api/app.py 與 src/devil/cards.py 以 __file__ 往上推算 frontend/、data/ 的位置,
# 非 editable 會把程式碼裝進 site-packages 而算錯路徑。
# --no-deps:相依已由 lock 檔裝好;--no-build-isolation:用 lock 檔裡的 setuptools,不另外下載
RUN pip install --no-cache-dir --no-deps --no-build-isolation -e .

# 卡圖不在映像檔裡(原廠版權,映像檔是公開的):由 compose 的 volume 掛到 /app/frontend/assets/cards
RUN mkdir -p frontend/assets/cards

# 版本號:CI 以觸發發布的 tag 名稱傳入(映像檔裡沒有 .git),/api/meta 回報、首頁顯示
ARG DEVIL_VERSION=dev
ENV DEVIL_VERSION=$DEVIL_VERSION

EXPOSE 8000

CMD ["uvicorn", "devil.api.app:app", "--host", "0.0.0.0", "--port", "8000"]
