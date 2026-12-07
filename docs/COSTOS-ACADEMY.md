# Presupuesto previo al despliegue — 6 diciembre 2026

Cuenta Academy verificada: `214325065388`; perfil exclusivo `barberia-academy`, región `us-east-1`. Autorización del usuario: máximo previsto **5 USD**, sin cuentas personales ni publicación GitHub.

| Concepto | Límite previsto | Estimación USD |
|---|---|---:|
| Dos EC2 Linux t3.medium, créditos standard | 3 horas × 2 × 0,0416 | 0,2496 |
| Dos IPv4 públicas dinámicas para salida/SSM | 3 horas × 2 × 0,005 | 0,0300 |
| Dos discos gp3 de 20 GiB, prestaciones básicas | 40 × 0,08 × 3/730 | 0,0132 |
| S3 temporal, SQS/DLQ, Lambda, DynamoDB, logs y tráfico | Reserva conservadora para <1 GiB de artefactos, <10.000 mensajes/operaciones y pruebas breves | 1,0000 |
| **Total previsto con reserva** | Sin asumir capa gratuita | **1,2928** |

Fuentes consultadas antes de crear recursos: [EC2 T3](https://aws.amazon.com/ec2/instance-types/t3/), [IPv4](https://aws.amazon.com/vpc/pricing/), [gp3](https://aws.amazon.com/ebs/general-purpose/), [SQS](https://aws.amazon.com/sqs/pricing/), [Lambda](https://aws.amazon.com/lambda/pricing/), [DynamoDB](https://aws.amazon.com/dynamodb/pricing/), [S3](https://aws.amazon.com/s3/pricing/).

Se reutilizan VPC/subred y LabRole/LabInstanceProfile. No NAT Gateway, ALB, EIP, RDS ni IAM nuevo. Ambos nodos en una AZ: máquinas independientes, sin afirmar tolerancia a caída de AZ. SSM administra sin SSH ni entrada pública. Swarm sólo admite tráfico entre miembros del grupo propio.

El temporizador apaga cada EC2 a las tres horas desde su arranque; **no es un límite de facturación AWS**. Los discos siguen cobrando al detener EC2. Tras verificar y respaldar PostgreSQL se retirará exclusivamente el despliegue temporal del proyecto, incluidos discos y artefactos. Los datos reales de facturación pueden aparecer con retraso; la cifra anterior es estimación, no gasto facturado.

Si la ejecución supera tres horas, cambia la arquitectura o falla la limpieza, recalcular antes de continuar; no reiniciar automáticamente los nodos. Mantener una reserva bajo 5 USD no autoriza retención indefinida.
