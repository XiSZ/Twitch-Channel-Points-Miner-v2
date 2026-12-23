FROM python:3.13-slim-trixie

WORKDIR /usr/src/app

COPY requirements.txt ./
RUN pip install --no-cache-dir --upgrade pip \
  && pip install --no-cache-dir -r requirements.txt

COPY ./ ./

ENTRYPOINT [ "python", "run.py" ]
