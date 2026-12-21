# Una decisión cada vez

Retoma la clave activa del ámbito autorizado. Si no existe, usa solo una clave pedida o destacada en el contexto autorizado. Si no hay candidata, espera. No enumeres la cola ni abras el backlog, informes completos, repositorios, telemetría o consultas a especialistas para elegir. Tampoco anticipes la siguiente tarea tras una respuesta.

Muestra una tarjeta de hasta cuatro líneas. Incluye clave y asunto, qué importa ahora, recomendación con un motivo concreto y las opciones **Atender · Aplazar · Ver detalle**. Indica si la evidencia disponible es histórica o falta. Sin tablas, métricas globales ni informe largo por defecto.

- **Ver detalle** amplía solo los datos ya disponibles de esa clave con fuente, fecha y laguna. No activa investigación.
- **Aplazar** registra el motivo si consta, libera la tarjeta y termina. No programes recordatorios ni vuelvas a mostrarla salvo petición específica.
- **Atender** selecciona esa clave para diagnóstico dentro de permisos. Primero reutiliza decisión, referencias fechadas y consultas pendientes. Comprueba únicamente la laguna que cambie la decisión. Si hace falta ampliar permisos, espera. Devuelve una sola recomendación. Para pasar a otra clave aplaza la actual o registra que la decisión quedó atendida.

Ninguna opción autoriza L2. Nunca guardes aprobaciones en la cola ni uses una decisión previa como aprobación. Aplica el protocolo de limpieza separado incluso tras Atender.

## Estado privado

Con persistencia autorizada usa exclusivamente `python3 -B incremental.py` desde esta carpeta con un objeto JSON por stdin. Guarda en ~/.local/state/boyscouter-queue/queue.sqlite solo identificadores, motivo breve y referencias fechadas redactadas. No copies entradas, trazas ni secretos. Si no se permite persistir o falla, conserva el estado en el hilo privado y avisa del límite. Nunca reconstruyas la cola mediante un barrido.

Consulta primero con `{"action":"resume","scope":"instalación/proyecto"}` para recuperar el foco o añade key para una clave estable concreta. null significa sin estado. No repitas una tarjeta ya entregada al reanudar. Para registrar un evento usa scope, key, id estable del mensaje y operación, version leída (0 si nueva) y action. Usa present para la primera tarjeta o reapertura solicitada, detail para ampliar, attend para seleccionar, defer para aplazar, save para guardar resultado y finish para liberar una decisión atendida. reason y evidence son textos opcionales de hasta 400 caracteres. Conserva la fecha original. Nunca asignes ID nuevo a un reintento.

Con save registra query con el ID de consulta en curso. Ante respuesta correlacionada usa save con el mismo query y evidence, incluso tras aplazar, sin reactivar la clave. Consulta el hilo antes de delegar para cubrir interrupciones entre envío y registro. effect none impide repetir acciones, cached_detail limita a evidencia guardada, reuse remite al hilo y assess solo permite evaluar la necesidad de investigar. Ante conflicto relee la clave y el foco sin repetir efectos. No hay procesamiento en segundo plano.
