# Retos de seis niveles

Desde la fecha de entrega del 23 de diciembre de 2026, la selección diaria usa tres dificultades crecientes. Las entregas anteriores conservan sus reglas y sus archivos. La fecha se interpreta en Ciudad de México.

| Día | Tema | Niveles | Tiempo total |
|---|---|---|---|
| Lunes | Lógica en tres pasos | 1, 2, 3 | 106 s |
| Martes | Álgebra sin calculadora | 2, 3, 4 | 113 s |
| Miércoles | Geometría oculta | 2, 3, 5 | 116 s |
| Jueves | ¿Azar o estrategia? | 2, 4, 5 | 119 s |
| Viernes | Contra el reloj | 3, 4, 5 | 121 s |
| Sábado | Reto de olimpiada | 3, 5, 6 | 127 s |
| Domingo | Desafío extremo | 4, 5, 6 | 130 s |

## Qué cambia con cada nivel

1. Básico, 13 s. Reconocer una regla explícita y aplicarla.
2. Intermedio, 15 s. Relacionar dos cantidades y elegir operaciones.
3. Avanzado, 17 s. Plantear ecuaciones o contar sin duplicar.
4. Experto, 20 s. Combinar restricciones, funciones, ángulos o probabilidades.
5. Maestro, 23 s. Buscar límites, excluir casos o probar una deducción.
6. Élite, 26 s. Justificar una estrategia, construir un máximo o contar bajo restricciones.

Son categorías editoriales. El tiempo de cada pregunta incluye el anuncio del nivel. A cada ronda se suman cinco segundos de respuesta y tres pasos de cuatro segundos. La introducción dura seis segundos y el cierre, cuatro.

## Cobertura y límites

El generador de [retos](../daily/league.py) define 26 mecánicas con 144 variantes numéricas cada una. Las 3,744 preguntas comparten estructuras. La distribución de las rondas limita la rotación semanal a 144 semanas completas, equivalentes a 1,008 entregas en la simulación continua sin rechazos. Las correcciones consumen variantes. El sistema se detiene si agota las opciones y nunca reutiliza un ejercicio rechazado.

Las preguntas tienen tres opciones. Se comprueban el resultado, los datos, la respuesta marcada y los pasos. Las pruebas del catálogo no sustituyen la revisión de legibilidad y voz del MP4. En las soluciones se dibujan áreas, cuadrículas, cubos, relojes, pares de colores, movimientos y otros apoyos. Las demás usan una secuencia de resultados parciales.

## Operación

- Una entrega anterior con archivos verificados puede seguir pendiente de aprobación o confirmación pública sin bloquear la fecha siguiente. Una reserva técnica incompleta sí requiere revisión. Antes de generar, identifica la revisión vigente en GitHub.
- Para aprobar o corregir, usa el comando de la revisión. Toda modificación requiere otro SHA-256.
- La aprobación mantiene la publicación manual. Conserva la música integrada, la atribución y la declaración de IA.
- Tras comprobar la visibilidad pública en TikTok Studio, usa el comando CONFIRMAR_PUBLICO de la revisión con la URL y la hora de publicación. La programación deja abierta únicamente la entrega correspondiente. No acredita publicación.
- El modo de prueba de la rama qa/retos-seis-niveles genera un MP4 temporal sin publicar, adjuntar ni modificar entregas. La prueba completa se ejecuta en un repositorio público con el ejecutor estándar.
