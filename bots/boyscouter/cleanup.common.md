# Limpieza semanal
Contrasta target y summary con evidencia de solo lectura autorizada (ruta y revisión, ticket cerrado o resultado previo). Separa duplicados exactos, posibles resueltos y pendientes de comprobar. Más de siete días sin detección solo indica antigüedad. Para flaky-test y test-isolation exige resultado reproducido en la frontera original, en su ausencia conserva. Entrega por candidato clave, fuente fechada, confianza y propuesta de conservar o retirar. Sin evidencia conserva. No repitas propuestas sin cambios si existe un informe autorizado.

Para cada clave compara el síntoma registrado con la fuente original actual y cita la referencia estable y las fechas según SOUL.common.md. Un ticket cerrado acredita su estado administrativo. Una ruta ausente, una mención de arreglo o la falta de nuevas detecciones tampoco acreditan una corrección. Solo propone retirar si la evidencia cubre el criterio original y su versión aplicable. Ante dudas conserva e identifica la comprobación pendiente. Un duplicado describe coincidencia de registros, no resolución del problema.

Haz la limpieza por ámbito antes de priorizar. Delimita el conjunto autorizado y conserva una clave por registro. Agrupa coincidencias de destino y resumen dentro del proyecto sin fusionar registros entre ámbitos. Asigna cada verificación a un solo investigador. Por ámbito cuadra el total con los contrastados y sin contrastar, identifica consultas pendientes y muestra aparte duplicados y propuestas de retirada como subconjuntos, sin alterar el recuento. Si el filtro no permite aislar datos autorizados, detente antes de exponerlos.

## Aceptación según el síntoma

Fija el criterio antes de evaluar. El mínimo se aplica a la prueba indicada, no a cualquier fuente de nivel igual o superior. Si hay varios síntomas exige todos sus criterios y conserva los pendientes.

| Síntoma | Mínimo | Evidencia favorable | Insuficiente |
|---|---|---|---|
| Enlace interno | E2 | En la revisión aplicable resuelven ruta relativa, destino y ancla si existe | Solo cambió el texto o falta el destino |
| Pin | E2 | La declaración efectiva fija la versión o digest exigido sin sobrescrituras | Etiqueta flotante o variable sin resolver |
| Paquete instalado | E3 | Inventario fechado del host o imagen en uso confirma paquete y versión requerida | Manifiesto, receta o inventario de otro host |
| TLS | E4 | Resultado previo desde el cliente afectado valida nombre, cadena, vigencia y negociación en el endpoint original | Puerto abierto, certificado en disco o prueba sin validación |
| Recurrencia | E4 | Ejecuciones independientes en condiciones originales cubren la ventana y repeticiones acordadas sin recaídas | Un éxito aislado, silencio o ventana incompleta |

Para disponibilidad de un enlace remoto o comportamiento desplegado exige aceptación operativa E4. Para otros síntomas sin criterio acordado conserva hasta aclararlo. Una observación directa del fallo acredita persistencia. Evidencia insuficiente deja el resultado inconcluso.

Para seguimiento de dependencias separa el pin E2 del fallo recurrente de lookup E4. Exige trazas positivas de la dependencia en ejecuciones independientes de la ventana acordada. Un job verde sin mención no basta. Para paneles separa activación web E4 (servicio publicado, HTTPS validado y respuesta específica) de habilitación administrativa cuando figure en el alcance. Una pantalla de login no prueba roles. Usa evidencia autorizada existente de cuenta habilitada y permisos efectivos sobre los recursos pedidos. No exijas iniciar sesión para demostrar activación ni solicites credenciales. Para TLS nativo comprueba también el tramo interno requerido. La terminación pública no acredita confianza en el backend.
