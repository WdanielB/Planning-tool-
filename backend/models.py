"""Esquemas Pydantic para las peticiones/respuestas de la API."""
from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


# ---- Modelos (códigos de baranda) ----
class ProcesoEstimado(BaseModel):
    proceso_id: int
    minutos_estimados: float = 0


class ModeloIn(BaseModel):
    codigo: str = Field(min_length=1)
    nombre: str = ""
    descripcion: str = ""
    estimados: list[ProcesoEstimado] = []


# ---- Órdenes ----
class OrdenIn(BaseModel):
    codigo_orden: Optional[str] = None
    modelo_id: int
    cantidad: int = Field(default=1, ge=1)
    fecha_entrega_objetivo: Optional[str] = None
    notas: str = ""


class OrdenUpdate(BaseModel):
    cantidad: Optional[int] = Field(default=None, ge=1)
    fecha_entrega_objetivo: Optional[str] = None
    notas: Optional[str] = None
    estado: Optional[str] = None


class MinutosManual(BaseModel):
    minutos_reales: float = Field(ge=0)


# ---- Códigos (catálogo de barandas con medidas y tiempo) ----
class CodigoRow(BaseModel):
    id: Optional[int] = None
    codigo: str = ""
    longitud_mm: int = 0
    cantidad: int = 1


class CodigosGuardar(BaseModel):
    rows: list[CodigoRow] = []
    eliminar: list[int] = []


# ---- Cortado / plan de corte ----
class ConfigIn(BaseModel):
    minutos_por_corte: Optional[float] = Field(default=None, gt=0)
    horas_por_dia: Optional[float] = Field(default=None, gt=0)
    dias_laborables: Optional[str] = None  # "1,2,3,4,5"
    hora_inicio: Optional[str] = None      # "08:00"


class TrabajoUpdate(BaseModel):
    nombre: Optional[str] = None
    minutos_por_corte: Optional[float] = Field(default=None, gt=0)
    fecha_inicio: Optional[str] = None
    minutos_restantes_override: Optional[float] = Field(default=None, ge=0)
    limpiar_override: bool = False


class EventoIn(BaseModel):
    tipo: str = "parada"
    minutos: float = Field(ge=0)
    descripcion: str = ""
    ocurrido_en: Optional[str] = None
