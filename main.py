# main.py
from fastapi import FastAPI, HTTPException, Query
from datetime import datetime
from typing import List, Optional

from models.tarea import TareaEntrada, TareaSalida, TareaActualizacion

app = FastAPI(
    title="API de Tareas",
    version="1.0.0"
)

# "Base de datos" en memoria
tareas_db: list[TareaSalida] = []
contador_id = 1


#| POST | `/tareas` | Crear tarea |
@app.post("/tareas", response_model=TareaSalida, status_code=201)
def crear_tarea(tarea_entrada: TareaEntrada):
    global contador_id

    nueva_tarea = TareaSalida(
        id=contador_id,
        titulo=tarea_entrada.titulo,
        descripcion=tarea_entrada.descripcion,
        prioridad=tarea_entrada.prioridad,
        completada=False,
        creada_en=datetime.utcnow(),
        completada_en=None,
        fecha_limite=tarea_entrada.fecha_limite,
    )

    tareas_db.append(nueva_tarea)
    contador_id += 1

    return nueva_tarea


#| GET | `/tareas` | Listar todas (filtrar por `?completada=true/false&prioridad=alta`) |
@app.get("/tareas", response_model=list[TareaSalida])
def listar_tareas(
    completada: Optional[bool] = Query(None),
    prioridad: Optional[str] = Query(None),
    ordenar: Optional[str] = Query(None),
    dir: Optional[str] = Query("asc"),
    limite: Optional[int] = Query(None, gt=0),
    pagina: Optional[int] = Query(1, gt=0)
):
    resultados = tareas_db.copy()

    # Filtro por completada
    if completada is not None:
        resultados = [t for t in resultados if t.completada == completada]

    # Filtro por prioridad
    if prioridad is not None:
        resultados = [t for t in resultados if t.prioridad == prioridad]

    # Ordenación
    if ordenar is not None:
        # Validar que el campo existe en TareaSalida
        campos_validos = {"id", "titulo", "prioridad", "creada_en", "completada", "fecha_limite"}

        if ordenar not in campos_validos:
            raise HTTPException(status_code=400, detail="Campo de ordenación no válido")

        reverse = dir == "desc"

        resultados.sort(key=lambda t: getattr(t, ordenar), reverse=reverse)

    # --- PAGINACIÓN ---
    if limite is not None:
        inicio = (pagina - 1) * limite
        fin = inicio + limite
        resultados = resultados[inicio:fin]

    return resultados


#| GET | `/tareas/{id}` | Obtener una tarea |
@app.get("/tareas/{id}", response_model=TareaSalida)
def obtener_tarea(id: int):
    # Buscar la tarea por ID
    for tarea in tareas_db:
        if tarea.id == id:
            return tarea

    # Si no se encontró, lanzar error 404
    raise HTTPException(status_code=404, detail="Tarea no encontrada")


#| PATCH | `/tareas/{id}` | Actualizar campos concretos |
@app.patch("/tareas/{id}", response_model=TareaSalida)
def actualizar_tarea(id: int, datos: TareaActualizacion):
    # Buscar la tarea
    for i, tarea in enumerate(tareas_db):
        if tarea.id == id:

            # Convertimos la tarea en dict para poder actualizarla
            tarea_dict = tarea.model_dump()

            # Convertimos los datos enviados en dict, ignorando None
            actualizaciones = datos.model_dump(exclude_unset=True)

            # Si el usuario marca completada=True, registramos timestamp
            if actualizaciones.get("completada") is True:
                actualizaciones["completada_en"] = datetime.utcnow()

            # Si el usuario marca completada=False, borramos completada_en
            if actualizaciones.get("completada") is False:
                actualizaciones["completada_en"] = None

            # Mezclamos los diccionarios
            tarea_actualizada = {**tarea_dict, **actualizaciones}

            # Creamos un nuevo objeto TareaSalida
            nueva_tarea = TareaSalida(**tarea_actualizada)

            # Reemplazamos en la lista
            tareas_db[i] = nueva_tarea

            return nueva_tarea

    raise HTTPException(status_code=404, detail="Tarea no encontrada")

#| DELETE | `/tareas/{id}` | Eliminar |
@app.delete("/tareas/{id}", status_code=200)
def eliminar_tarea(id: int):
    for i, tarea in enumerate(tareas_db):
        if tarea.id == id:
            tareas_db.pop(i)
            return {"mensaje": "Tarea eliminada correctamente"}

    raise HTTPException(status_code=404, detail="Tarea no encontrada")


#| POST | `/tareas/{id}/completar` | Marcar como completada (registrar timestamp) |
@app.post("/tareas/{id}/completar", response_model=TareaSalida)
def completar_tarea(id: int):
    for i, tarea in enumerate(tareas_db):
        if tarea.id == id:

            # Si ya estaba completada, no hacemos nada especial
            if tarea.completada:
                return tarea

            tarea_dict = tarea.model_dump()

            tarea_dict["completada"] = True
            tarea_dict["completada_en"] = datetime.utcnow()

            nueva_tarea = TareaSalida(**tarea_dict)
            tareas_db[i] = nueva_tarea

            return nueva_tarea

    raise HTTPException(status_code=404, detail="Tarea no encontrada")

#| GET | `/tareas/estadisticas` | Resumen: total, completadas, pendientes por prioridad |
@app.get("/tareas/estadisticas")
def estadisticas_tareas():
    total = len(tareas_db)
    completadas = sum(1 for t in tareas_db if t.completada)
    pendientes = total - completadas

    pendientes_por_prioridad = {
        "baja": sum(1 for t in tareas_db if not t.completada and t.prioridad == "baja"),
        "media": sum(1 for t in tareas_db if not t.completada and t.prioridad == "media"),
        "alta": sum(1 for t in tareas_db if not t.completada and t.prioridad == "alta"),
    }

    return {
        "total": total,
        "completadas": completadas,
        "pendientes": pendientes,
        "pendientes_por_prioridad": pendientes_por_prioridad
    }

#Implementa `POST /tareas/lote` para crear varias tareas a la vez
@app.post("/tareas/lote", response_model=list[TareaSalida], status_code=201)
def crear_tareas_lote(tareas: list[TareaEntrada]):
    global contador_id

    nuevas_tareas = []

    for t in tareas:
        nueva = TareaSalida(
            id=contador_id,
            titulo=t.titulo,
            descripcion=t.descripcion,
            prioridad=t.prioridad,
            completada=False,
            creada_en=datetime.utcnow(),
            completada_en=None,
            fecha_limite=t.fecha_limite
        )

        tareas_db.append(nueva)
        nuevas_tareas.append(nueva)
        contador_id += 1

    return nuevas_tareas
