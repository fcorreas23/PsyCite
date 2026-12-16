"""Herramientas del cierre del Gate 3 (curso), separadas del servicio.

No son parte de PsyCite: generan y comprueban la evidencia de la entrega (matrices de riesgos y de
pruebas, guion de la defensa, ensayo de la demo, prueba en frío, comprobaciones de la entrega y de
Docker, y el verificador con su rúbrica). Se ejecutan desde la raíz del repositorio:

    python -m gate3.verificar                       # puntaje sin Docker (PROVISIONAL)
    python -m gate3.verificar --con-docker --escribir
"""
