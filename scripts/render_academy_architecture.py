"""Add the actual Academy topology to draw.io and export a standalone SVG."""
from pathlib import Path
import html
import xml.etree.ElementTree as ET

root = Path(__file__).resolve().parents[1]
path = root / 'docs/arquitectura.drawio'
tree = ET.parse(path)
document = tree.getroot()
for diagram in list(document.findall('diagram')):
    if diagram.get('id') == 'academy-real':
        document.remove(diagram)
diagram = ET.SubElement(document, 'diagram', id='academy-real', name='AWS Academy - despliegue real 2026-12-06')
model = ET.SubElement(diagram, 'mxGraphModel', page='1', pageWidth='1400', pageHeight='1000')
cells = ET.SubElement(model, 'root')
ET.SubElement(cells, 'mxCell', id='0')
ET.SubElement(cells, 'mxCell', id='1', parent='0')
svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="1400" height="1000" viewBox="0 0 1400 1000">',
       '<defs><marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto"><path d="M0 0L10 5L0 10z" fill="#334155"/></marker></defs>',
       '<rect width="1400" height="1000" fill="#f8fafc"/>']
def box(id, x, y, w, h, lines, fill='#fff', size=19):
    c = ET.SubElement(cells, 'mxCell', id=id, parent='1', vertex='1', value='\n'.join(lines), style=f'rounded=1;whiteSpace=wrap;html=0;fillColor={fill};fontSize={size}')
    ET.SubElement(c, 'mxGeometry', x=str(x), y=str(y), width=str(w), height=str(h), **{'as':'geometry'})
    svg.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="{fill}" stroke="#94a3b8"/>')
    for n, line in enumerate(lines):
        yy = y + h/2 - (len(lines)-1)*(size+8)/2 + size/3 + n*(size+8)
        svg.append(f'<text x="{x+w/2}" y="{yy}" font-family="Arial" font-size="{size}" text-anchor="middle" fill="#0f172a">{html.escape(line)}</text>')
def edge(id, source, target, points, label, x, y):
    c=ET.SubElement(cells,'mxCell',id=id,parent='1',edge='1',source=source,target=target,value=label,style='edgeStyle=orthogonalEdgeStyle;endArrow=block;html=0;labelBackgroundColor=#f8fafc;')
    ET.SubElement(c,'mxGeometry',relative='1',**{'as':'geometry'})
    svg.append(f'<path d="{points}" fill="none" stroke="#334155" stroke-width="2" marker-end="url(#arrow)"/>')
    svg.append(f'<text x="{x}" y="{y}" font-family="Arial" font-size="17" text-anchor="middle" fill="#334155">{html.escape(label)}</text>')
box('title',30,20,1340,70,['Barbería EFT · AWS Academy · us-east-1 · cuenta 214325065388'],'#dbeafe',26)
box('admin',30,120,620,85,['Equipo local · perfil barberia-academy','CloudFormation / SSM · artefactos en S3 privado'],'#e0e7ff')
box('ci',750,120,620,85,['GitHub Actions preparado · runner Windows dedicado','Ejecución remota pendiente de autorización de publicación'],'#fef3c7')
box('network',30,240,1340,70,['VPC existente · us-east-1a · SG propio sin ingreso público · IMDSv2 + LabInstanceProfile'],'#e2e8f0')
box('manager',60,350,570,185,['EC2 manager · t3.medium · 172.31.0.62','Notificaciones Java 17 · lecturas JPA','PostgreSQL 16 · volumen gp3 · Flyway','i-0f6b207e80f0ef1a9'],'#dcfce7')
box('worker',770,350,570,185,['EC2 worker · t3.medium · 172.31.15.215','API Spring Boot · Java 17 · 2 réplicas al cierre','Outbox transaccional · escalado validado 1/2/3','i-08877371990ecd348'],'#dcfce7')
edge('overlay','manager','worker','M630 440 L770 440','Overlay cifrada',700,420)
box('sqs',1010,630,330,100,['Amazon SQS','Citas + DLQ'],'#fef3c7')
box('lambda',520,630,330,100,['AWS Lambda · Python 3.12','LabRole · lotes parciales'],'#ffedd5')
box('ddb',60,630,300,100,['DynamoDB on-demand','eventId + GSI CitaIndex'],'#dbeafe')
edge('outbox','worker','sqs','M1175 535 L1175 630','Outbox / HTTPS',1255,588)
edge('trigger','sqs','lambda','M1010 680 L850 680','Evento SQS',930,662)
edge('put','lambda','ddb','M520 680 L360 680','PutItem',440,662)
edge('query','ddb','manager','M210 630 L210 535','Query HTTPS',300,588)
box('limit',30,790,1340,170,['Escalado API 1 / 2 / 3; PostgreSQL fijado al manager, sin replicación de base de datos.',
    'Dos EC2 independientes en una AZ: no acredita tolerancia a caída de AZ ni recuperación automática de PostgreSQL.',
    'Apagado a las 3 horas; respaldar y retirar recursos temporales para conservar crédito.',
    'Las evidencias fechadas conservan el despliegue aunque los recursos se retiren después.'],'#e2e8f0',19)
svg.append('</svg>')
tree.write(path, encoding='utf-8', xml_declaration=True)
(root / 'docs/arquitectura-academy.svg').write_text('\n'.join(svg), encoding='utf-8')
