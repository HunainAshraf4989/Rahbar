FROM python:3.12-slim
RUN useradd -m -u 1000 user
ENV HOME=/home/user OMP_NUM_THREADS=2 TOKENIZERS_PARALLELISM=false
RUN pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu torch==2.13.0+cpu && \
    pip install --no-cache-dir sentence-transformers==5.7.0 transformers==5.16.1 fastapi==0.138.1 uvicorn==0.49.0
USER user
WORKDIR /home/user/app
COPY --chown=user:user app.py .
RUN python -c "from app import load_model; load_model()"
ENV HF_HUB_OFFLINE=1
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "7860", "--no-access-log"]
