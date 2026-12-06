"""Actualiza draw.io y exporta el diagrama local como SVG sin servicios externos."""
from pathlib import Path
import html
import xml.etree.ElementTree as ET

root = Path(__file__).resolve().parents[1]
path = root / "docs/arquitectura.drawio"
tree = ET.parse(path)
file = tree.getroot()
cloud = file.find("diagram")
cloud.set("name", "AWS preparado - no desplegado")
for cell in cloud.iter("mxCell"):
    if cell.get("id") == "cf":
        cell.set("value", "CloudFormation\ncloud.yml + compute.yml\nEC2 + IAM + serverless")
for old in list(file.findall("diagram")):
    if old.get("id") == "swarm-local":
        file.remove(old)
diagram = ET.SubElement(file, "diagram", id="swarm-local", name="Swarm local - validado")
model = ET.SubElement(diagram, "mxGraphModel", page="1", pageWidth="1400", pageHeight="900", grid="1")
cells = ET.SubElement(model, "root")
ET.SubElement(cells, "mxCell", id="0")
ET.SubElement(cells, "mxCell", id="1", parent="0")
svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="1400" height="900" viewBox="0 0 1400 900">',
       '<defs><marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="#334155"/></marker></defs>',
       '<rect width="1400" height="900" fill="#f8fafc"/>']


def box(id, x, y, w, h, lines, color="#ffffff", size=20, top=False):
    cell = ET.SubElement(cells, "mxCell", id=id, parent="1", vertex="1", value="\n".join(lines),
        style=f"rounded=1;whiteSpace=wrap;html=0;fillColor={color};strokeColor=#94a3b8;fontSize={size};verticalAlign={'top' if top else 'middle'};spacingTop=15;")
    ET.SubElement(cell, "mxGeometry", x=str(x), y=str(y), width=str(w), height=str(h), **{"as": "geometry"})
    svg.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="14" fill="{color}" stroke="#94a3b8"/>')
    first = y + 32 if top else y + h / 2 - (len(lines)-1) * (size+8)/2 + size/3
    for i, line in enumerate(lines):
        svg.append(f'<text x="{x+w/2}" y="{first+i*(size+8)}" text-anchor="middle" font-family="Arial,sans-serif" font-size="{size}" fill="#0f172a">{html.escape(line)}</text>')


def edge(id, source, target, x1, y1, x2, y2, label, lx, ly):
    cell = ET.SubElement(cells, "mxCell", id=id, parent="1", edge="1", source=source, target=target,
        value=label, style="edgeStyle=orthogonalEdgeStyle;endArrow=block;html=0;fontSize=16;labelBackgroundColor=#f8fafc;")
    ET.SubElement(cell, "mxGeometry", relative="1", **{"as": "geometry"})
    svg.append(f'<path d="M{x1} {y1} L{x2} {y2}" stroke="#334155" stroke-width="2.5" fill="none" marker-end="url(#arrow)"/>')
    svg.append(f'<text x="{lx}" y="{ly}" text-anchor="middle" font-family="Arial,sans-serif" font-size="17" fill="#334155">{html.escape(label)}</text>')


box("title", 30, 15, 1340, 65, ["Barbería EFT · Fase 09 · Swarm local"], "#dbeafe", 28)
box("desktop", 30, 100, 1340, 610, ["Docker Desktop · motores DinD propios · sin puertos publicados"], "#eef2ff", 22, True)
box("manager", 80, 180, 540, 380, ["eft-manager · nodo manager"], "#ffffff", 22, True)
box("worker", 780, 180, 540, 380, ["eft-worker · nodo worker"], "#ffffff", 22, True)
box("api-manager", 140, 270, 420, 80, ["API Barbería · Java 17", "Spring Boot · outbox transaccional"], "#dcfce7", 20)
box("pg", 140, 420, 420, 85, ["PostgreSQL 16", "Volumen local fijado al manager"], "#e2e8f0", 20)
box("api-worker", 840, 270, 420, 80, ["API Barbería · Java 17", "Réplicas distribuidas por nodo"], "#dcfce7", 20)
box("notif", 840, 420, 420, 85, ["Notificaciones · Java 17", "Lecturas JPA · fixture sin AWS"], "#dcfce7", 20)
edge("e-api", "api-worker", "pg", 840, 310, 560, 420, "JDBC / overlay", 705, 350)
edge("e-jpa", "api-manager", "pg", 350, 350, 350, 420, "JDBC / JPA", 440, 390)
edge("e-notif", "notif", "pg", 840, 462, 560, 462, "JDBC entre nodos", 700, 445)
box("overlay", 80, 605, 1240, 65, ["Overlay cifrada · VIP / HTTP · secreto Swarm · escala API: 1 → 2 → 3 → 2"], "#dbeafe", 22)
box("limits", 30, 745, 1340, 125, ["Validación local: stack, comunicación entre nodos, CRUD, carga y persistencia al escalar.",
    "Ambos nodos comparten el mismo equipo físico: no acredita alta disponibilidad entre máquinas.",
    "AWS preparado en otra página del draw.io; EC2 / SQS / Lambda / DynamoDB aún no desplegados."], "#fef3c7", 19)
svg.append("</svg>")
tree.write(path, encoding="utf-8", xml_declaration=True)
(root / "docs/arquitectura-local.svg").write_text("\n".join(svg), encoding="utf-8")
