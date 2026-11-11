from fastapi import FastAPI

app = FastAPI(title="WattPredict")


@app.get("/health")
def health():
    return {"status": "ok"}