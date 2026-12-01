from fastapi import FastAPI
from src.data.synthetic_city import load_clearwell
from src.routing.pathfinding import find_accessible_route

app = FastAPI()
graph = load_clearwell()

@app.get("/")
def health_check():
    return {"status": "ok"}

@app.get("/route")
def get_route(source: str, target: str):
    path, cost = find_accessible_route(graph, source, target)
    return {"path": path, "cost": cost}