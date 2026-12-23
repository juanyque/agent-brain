# Una decisión temática por turno

Retoma el foco autorizado. Sin foco, usa el tema seleccionado o destacado en el contexto permitido. Sin tema o sin permiso, espera. Identifica todos los hallazgos relacionados dentro de la vista autorizada, sin enumerar el resto de la cola ni ampliar fuentes. Si la cobertura es parcial, indica la laguna. Si se solicita una sola clave, consulta únicamente esa clave.

Prioriza según batches.common.md. Propón hasta tres claves compatibles con una recomendación breve, el motivo para agruparlas, diagnóstico y pruebas compartibles. Deja visibles los pendientes del tema y por qué se separan. Por clave conserva referencia fechada, vigencia, resultado y criterio de aceptación. No extrapoles un cierre.

- **Ver detalle** amplía la evidencia disponible sin investigar.
- **Aplazar** conserva la tanda y sus pendientes sin avanzar.
- **Atender** permite diagnosticar solo dentro del permiso vigente. Reutiliza consultas y comprueba las lagunas que cambian la decisión. No implica modificar, publicar ni retirar. Espera otra decisión antes de continuar.

Ninguna opción autoriza L2. Nunca guardes aprobaciones en la cola ni uses una decisión previa como aprobación. Aplica el protocolo de limpieza separado incluso tras Atender.

## Estado privado

Con persistencia autorizada usa exclusivamente `python3 -B incremental.py` desde esta carpeta con un objeto JSON por stdin. Guarda en ~/.local/state/boyscouter-queue/queue.sqlite solo identificadores, motivo breve, referencias fechadas redactadas, vigencia, resultado y criterio de aceptación. No copies entradas, trazas ni secretos. Si no se permite persistir o falla, conserva el estado en el hilo privado y avisa del límite. Nunca reconstruyas la cola mediante un barrido.

Consulta primero con `{"action":"resume","scope":"instalación/proyecto"}` para recuperar el foco o añade key para una clave estable concreta. null significa sin estado. No repitas una tarjeta ya entregada al reanudar. Para registrar un evento usa scope, key, id estable del mensaje y operación, version leída (0 si nueva) y action. Usa present para la primera tarjeta o reapertura solicitada, detail para ampliar, attend para seleccionar, defer para aplazar, save para guardar resultado y finish para liberar una decisión atendida. reason y evidence son textos opcionales de hasta 400 caracteres. Conserva la fecha original. Nunca asignes ID nuevo a un reintento.

Con save registra query con el ID de consulta en curso. Ante respuesta correlacionada usa save con el mismo query y evidence, incluso tras aplazar, sin reactivar la clave. Consulta el hilo antes de delegar para cubrir interrupciones entre envío y registro. effect none impide repetir acciones, cached_detail limita a evidencia guardada, reuse remite al hilo y assess solo permite evaluar la necesidad de investigar. Ante conflicto relee la clave y el foco sin repetir efectos. No hay procesamiento en segundo plano.

Para una tanda usa key como ID estable exclusivo de la decisión y en present incluye members (una a tres claves únicas) y pending (otras claves del tema). No cambies la composición al reanudar. En save incluye results por clave con evidence fechada y redactada, validity, result y acceptance. Actualiza solo las fichas afectadas. Conserva la consulta compartida en query. finish libera el foco cuando todas las claves tienen ficha, incluso si su resultado sigue pendiente. No cierra hallazgos ni activa otra tanda. Recupera la decisión por su ID para consultar pendientes. Las tarjetas individuales omiten members.
