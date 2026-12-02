from fastapi import FastAPI, HTTPException
from src.data.synthetic_city import load_clearwell
from src.data.clearwell_names import build_name_maps
from src.routing.pathfinding import find_accessible_route

app = FastAPI()
graph = load_clearwell()
id_to_name, name_to_id = build_name_maps(graph)

def _resolve_node(value):
    """Accepts either a real node id ("ot_0_0") or its creative place name
    ("Market St & Cobblestone Ave, Old Town") -- tries the name lookup
    first since that's what a person actually typed, falls back to
    treating it as a raw id for anyone still using ids directly.
    """
    if value in name_to_id:
        return name_to_id[value]
    if value in graph.nodes:
        return value
    raise HTTPException(status_code=404, detail=f"No such place or node id: {value!r}")

@app.get("/")
def health_check():
    return {"status": "ok"}

@app.get("/places")
def list_places():
    """All real Clearwell nodes, by their creative name, for a client to
    build a search/picker UI instead of asking someone to type a raw id.
    """
    return {"places": sorted(id_to_name.values())}

@app.get("/route")
def get_route(source: str, target: str):
    source_id = _resolve_node(source)
    target_id = _resolve_node(target)
    path, cost = find_accessible_route(graph, source_id, target_id)
    named_path = [id_to_name[node_id] for node_id in path]
    return {"path": path, "named_path": named_path, "cost": cost}