FROM python:3.10-slim

WORKDIR /app

COPY requirements.txt ./

RUN pip install --upgrade pip && for i in 1 2 3 4 5; do if pip install --default-timeout=2000 -r requirements.txt; then exit 0; fi; sleep 5; done; exit 1

COPY . .

EXPOSE 8501

CMD ["streamlit", "run", "app.py", "--server.address=0.0.0.0"]
