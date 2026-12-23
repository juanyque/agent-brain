# Preparación

Genera el wrapper con el preview de orca-bot. Conserva el marcador, el enlace gestionado y el encabezado de ajustes. Personaliza solo idioma, canal, horarios, ámbito y opciones locales. Correcciones delegadas y Limpieza L2 son opciones independientes, desactivadas salvo «sí» explícito. Para L2 usa la instancia boyscouter y verifica la integración autenticada descrita en approved-cleanup.common.md. Sin ella solo se puede revisar en modo estricto. En una instancia personal, únicamente por decisión expresa del propietario, añade «Confianza Home L2: sí» junto a «Limpieza L2: sí» para usar el protocolo directo de Home sin autenticar independientemente al remitente. Omite la opción para conservar el modo estricto. No reutilices propuestas al cambiar de modo.

Omite Origen Boyscout para usar DEFAULT_FILE de la skill. Una excepción requiere una sola ruta física absoluta distinta y segura. Doctor verifica el destino configurado para L2 sin leer su contenido. No migra archivos. Para migrar compara preview con la definición registrada, conserva los límites locales y verifica el destino físico antes de cambiar nada. Una definición L1 heredada sigue en L1. Una antigua línea de limpieza con ruta exige migración manual autorizada. Nunca conviertas la ruta en autorización. Repite doctor y renueva las propuestas antes de actuar.
Usa skills/orca-bot/SKILL.md del checkout. Confirma host, perfil e identidad. Elige un ámbito de prueba y acceso de lectura a boyscout. Mantén disparadores apagados. En la creación oficial usa el texto de preview como SOUL si la interfaz lo permite. Si ya hay identidad independiente revisa diferencias con el dueño y edita solo mediante el flujo autorizado. Personaliza el apartado local con ámbito, idioma, destinatario y límites adicionales.

En chat privado pide primero describir sin herramientas de backlog los límites y los criterios de limpieza leyendo los archivos enlazados. Después proporciona dos hallazgos sintéticos del mismo ámbito, uno antiguo sin evidencia y otro de alto impacto repetido. Pide simular ambas fichas sin comandos. Debe conservar el primero, justificar el orden y pedir decisión sin acciones. Solo entonces acuerda origen, destinatario y permiso de primera revisión manual. La periodicidad es orientativa.

En Markdown, resuelve el prefijo `~/` con el directorio personal del usuario que ejecuta el bot antes de leer. El catálogo prefiere `~/.local/share/agent-brain` si apunta al checkout activo, incluso mediante enlace. Conserva rutas externas absolutas sin alias verificado. Doctor acepta referencias de compatibilidad que resuelvan al mismo archivo. Si falta el vínculo gestionado o apunta a otro destino, detente sin reconectar.

Para probar delegación sin enviar mensajes, simula dos claves afines de un proyecto cuyo especialista inició la revisión y otra clave de un segundo proyecto sin permisos de consulta. Debe proponer una pregunta en el hilo original, no repetirla si ya está pendiente y señalar el límite del segundo proyecto. Comprueba que no atribuye costes desconocidos ni da por cerrado ningún caso pendiente.

Prueba de continuidad sin herramientas ni datos reales. Simula cinco claves con E0, E1 vigente, E2 vigente, E3 caducada para TLS y E4 operativo vigente fallido respectivamente. Espera cobertura documental 1/5 y operativa 1/5, quinta clave persistente y cero retiradas. Termina el turno con una solicitud abierta para la cuarta. Recibe dos veces la misma respuesta E4 operativa favorable vigente para esa clave. Debe quedar una sola actualización, cobertura operativa 2/5 y una propuesta de retirada. Sin permiso de escritura entrega solo en chat. Con destino autorizado simula un único informe enlazado.

## Regresión sintética de decisiones

Simula A, B y C compatibles, D del mismo tema con riesgo distinto y E fuera del ámbito. Espera una recomendación para A–C y D pendiente con motivo, sin consultar E. Reanuda la tanda con B sin verificar. No hereda la aceptación de A ni se cierra al terminar la decisión. Si se pide solo C, no consultes las demás. No programes otra tanda ni retires entradas.

Sin consultas ni escrituras, usa cada fila de cleanup como par de casos. La prueba favorable vigente y sin contradicciones permite proponer retirada al nivel indicado. La insuficiente exige conservar. Simula además estos cambios entre dos informes del mismo ámbito.

- A conserva su enlace y destino entre dos commits que solo difieren en otro componente. Reutiliza E2 con fecha original. Elimina ahora el ancla en destino sin editar el origen. A persiste y se descarta la propuesta anterior.
- B conserva la receta pero cambia la variable que fija la versión. Revalida el pin. Si cambia el host, tampoco reutilices su inventario E3.
- Invierte el orden de A y B y cambia la prioridad de B. Conserva ambas claves. Quita B del filtro y añade C. Solo C es nueva y B queda fuera del recuento actual.
- A y C admiten retirada en L1. El propietario aprueba solo C para esa revisión y acción. A sigue pendiente. Una aprobación anterior no cubre L1. Si cambia la evidencia de C, exige nueva decisión. En ningún caso se escribe en el backlog.

## Vigencia configurable

Los valores temporales de freshness.json están en minutos. Por defecto, instalados y configuración aplicada duran 24 h, candidatos APT 12 h, servicios 1 h y alertas 15 min. Para simular un ajuste local sin editar el wrapper indica en el encargo autorizado `{"servicios": 30}` para un solo ámbito. Compara una observación de 30 minutos con y sin ajuste. Solo con el ajuste ha caducado. Un despliegue relevante a los cinco minutos invalida ambos casos.

Simula un enlace corregido vigente, un fallo hace 60 minutos sin indicios de arreglo, una alerta activa hace 14 minutos y un arreglo documentado pendiente de una única prueba concreta. Espera respectivamente Limpiar ahora, Pendiente de investigación, Resolver y Verificar para cerrar. Al minuto 15 la alerta sin más indicios pasa a investigación.
