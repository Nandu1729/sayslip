FROM python:3.12-slim AS application
WORKDIR /srv
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 DATABASE_PATH=/data/sayslip.db
RUN apt-get update && apt-get install -y --no-install-recommends espeak-ng \
    && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app
COPY config ./config
COPY web ./web
RUN mkdir -p /data
EXPOSE 8000
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]

FROM debian:bookworm-slim AS speech-download
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl \
    && rm -rf /var/lib/apt/lists/*

FROM speech-download AS recognizer-build
RUN apt-get update && apt-get install -y --no-install-recommends cmake g++ make \
    && rm -rf /var/lib/apt/lists/*
RUN curl -fsSL --retry 3 https://codeload.github.com/ggml-org/whisper.cpp/tar.gz/refs/tags/v1.8.3 -o /tmp/whisper.tar.gz \
    && echo '870ba21409cdf66697dc4db15ebdb13bc67037d76c7cc63756c81471d8f1731a  /tmp/whisper.tar.gz' | sha256sum -c \
    && tar -xf /tmp/whisper.tar.gz -C /tmp \
    && cmake -S /tmp/whisper.cpp-1.8.3 -B /tmp/whisper-build -DCMAKE_BUILD_TYPE=Release \
       -DBUILD_SHARED_LIBS=OFF -DWHISPER_BUILD_TESTS=OFF -DGGML_NATIVE=OFF -DGGML_OPENMP=OFF \
    && cmake --build /tmp/whisper-build --target whisper-cli --parallel 2

FROM speech-download AS speech-model
RUN curl -fsSL --retry 3 https://huggingface.co/balasriharsha/dragonfly/resolve/d84fdaeaf6d2c63e57f87f57f9de7c2648938ce6/ggml-dragonfly-q5_0.bin -o /dragonfly.bin \
    && echo 'ba7867ccc4a8aede6b46f7278314d0c1ee776b96b5209290686bbb812bf7884f  /dragonfly.bin' | sha256sum -c

FROM application AS multilingual
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg libstdc++6 \
    && rm -rf /var/lib/apt/lists/*
COPY --from=recognizer-build /tmp/whisper-build/bin/whisper-cli /usr/local/bin/whisper-cli
COPY --from=speech-model /dragonfly.bin /opt/sayslip/dragonfly.bin

FROM application AS runtime
