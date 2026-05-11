FROM python:3.10

WORKDIR /var/www
RUN #apt update &&  \
#    apt install tzdata build-base gcc libc-dev g++ make git bash
ENV PYTHONDONTWRITEBYTECODE 1
ENV PYTHONUNBUFFERED 1
EXPOSE 8000
COPY ./requirements.txt ./

RUN pip3 install --no-cache-dir --upgrade -r /var/www/requirements.txt

COPY ./ ./

CMD uvicorn main:app --host 0.0.0.0 --port 8080 --reload