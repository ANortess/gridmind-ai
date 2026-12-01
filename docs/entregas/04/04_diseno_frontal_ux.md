# Entrega 04 — Diseño del frontal y experiencia de usuario

**Proyecto:** GridMind AI  
**Ámbito:** Inteligencia energética y predicción del mercado eléctrico  
**Tipo de producto:** Plataforma web de análisis y previsión energética  
**Estado:** Prototipo funcional del frontal del MVP

## 1. Utilidad y valor del producto

### 1.1. Usuario objetivo

GridMind AI está orientado principalmente a personas interesadas en comprender la evolución del mercado eléctrico español sin necesidad de disponer de conocimientos avanzados de programación, ciencia de datos o funcionamiento del sistema eléctrico.

Entre los usuarios potenciales se encuentran estudiantes, investigadores, analistas energéticos y pequeños consumidores o gestores interesados en consultar tendencias del mercado y disponer de referencias sobre su evolución futura.

El diseño prioriza la accesibilidad de la información para un usuario no especialista, manteniendo la posibilidad de consultar indicadores y datos más detallados.

### 1.2. Problema que se pretende resolver

La información del sistema eléctrico se encuentra distribuida en numerosos indicadores, series temporales y ámbitos geográficos. Aunque estos datos están disponibles a través de fuentes como e·sios, su interpretación puede resultar compleja para usuarios que no conocen los identificadores, las unidades de medida o las diferencias entre datos previstos, programados y medidos.

Además, la consulta histórica no siempre proporciona una visión de lo que podría ocurrir en jornadas posteriores.

GridMind AI aborda estas dificultades mediante una plataforma que reúne visualización histórica, exploración de indicadores, comparación geográfica y predicciones de precios.

### 1.3. Propuesta de valor

La propuesta consiste en transformar datos eléctricos y resultados de modelos de aprendizaje automático en información visual, organizada y comprensible.

El usuario podrá:

- Consultar la evolución del precio mayorista SPOT.
- Explorar datos de demanda y generación eléctrica.
- Seleccionar indicadores, periodos y ámbitos geográficos.
- Comparar precios entre países y, cuando los datos lo permitan, generación entre territorios.
- Consultar estimaciones de precios para el día siguiente y para un horizonte semanal.
- Identificar las limitaciones de las predicciones y la antigüedad de los datos utilizados.

### 1.4. Funcionalidades esenciales del MVP

El frontal se organiza en cinco apartados principales:

| Apartado | Funcionalidad principal |
|---|---|
| Inicio | Resumen del mercado con indicadores clave y evolución del precio SPOT. |
| Análisis energético | Visualización temática de precios, demanda y generación. |
| Explorar datos | Consulta de los indicadores seleccionados de e·sios, con contexto explicativo y filtros. |
| Geografía energética | Comparación territorial de series compatibles, incluyendo precios SPOT por países. |
| Predicciones | Presentación de estimaciones diarias y semanales elaboradas mediante modelos Ridge Regression. |

El valor principal no consiste en ofrecer una decisión automática, sino en proporcionar información que ayude al usuario a interpretar tendencias y comparar escenarios.

Por ejemplo, una persona puede identificar las horas con precios mayoristas estimados más altos o más bajos, comparar jornadas y utilizar esta referencia como apoyo para planificar determinados consumos flexibles. Estas estimaciones no equivalen al precio final de una factura ni garantizan el comportamiento futuro del mercado.

## 2. Flujo de usuario

Se ha diseñado un recorrido sencillo, basado en una navegación lateral permanente y en controles contextuales dentro de cada apartado.

### 2.1. Flujo principal: consulta de una predicción

**Paso 1. Acceso a la plataforma**

El usuario abre GridMind AI y accede a la pantalla de Inicio. Allí encuentra una visión general del mercado mediante indicadores clave y un gráfico de evolución del precio SPOT.

**Paso 2. Navegación a Predicciones**

Desde el menú lateral selecciona el apartado «Predicciones», sin necesidad de conocer rutas técnicas ni ejecutar scripts.

**Paso 3. Selección de la información**

El usuario consulta el pronóstico del día siguiente o la previsión semanal. La interfaz organiza ambos horizontes de manera diferenciada, evitando confundir estimaciones de corto plazo con predicciones más lejanas.

**Paso 4. Visualización del resultado**

La plataforma presenta los precios estimados en euros por megavatio hora (€/MWh), asociados a fechas y horas concretas. Se utilizan gráficos y valores resumidos para facilitar la interpretación.

**Paso 5. Interpretación y posible decisión**

El usuario identifica patrones, horas o jornadas con mayores y menores precios estimados y utiliza esa información como orientación para su análisis o planificación.

La plataforma comunica que se trata de resultados experimentales de modelos predictivos y que existe incertidumbre.

### 2.2. Flujo complementario: análisis de datos históricos

El usuario puede acceder a «Análisis energético» para elegir precios, demanda o generación, seleccionar un periodo temporal y observar su evolución.

Si necesita mayor detalle, puede abrir «Explorar datos», escoger un indicador específico y un ámbito geográfico, y consultar el histórico correspondiente.

Los indicadores incorporan explicaciones sobre qué representan y cómo deben interpretarse.

### 2.3. Flujo complementario: comparación geográfica

Desde «Geografía energética», el usuario selecciona territorios y un periodo de análisis.

Para los precios SPOT, la aplicación compara series de los países disponibles mediante horas UTC comunes, de modo que las estadísticas correspondan a intervalos equivalentes.

En generación territorial, se selecciona un indicador y varias zonas de ese mismo indicador. Cuando la unidad o la denominación geográfica todavía requiere validación, se evita presentar etiquetas que puedan inducir a error.

### 2.4. Representación resumida del recorrido

**Acceso → Inicio → Selección del apartado → Elección de filtros o horizonte → Visualización → Interpretación del resultado.**

Este recorrido minimiza los pasos necesarios para obtener información útil y permite profundizar únicamente cuando el usuario lo necesita.

## 3. Diseño del frontal

### 3.1. Enfoque visual

Se ha optado por una interfaz web de estilo oscuro, con una navegación lateral fija, tarjetas de indicadores, gráficos temporales y filtros agrupados por función.

La pantalla principal actúa como punto de entrada y evita concentrar todos los gráficos disponibles en una única vista. El análisis detallado se distribuye entre páginas especializadas.

La interfaz se ha desarrollado como prototipo funcional utilizando React y Vite. Las visualizaciones emplean componentes gráficos adaptables al espacio disponible.

### 3.2. Mockup de la pantalla principal

![Pantalla principal de GridMind AI con resumen del mercado eléctrico](../../imagenes/04_mockup_inicio.png)

*Figura 1. Diseño del frontal principal de GridMind AI. La vista reúne los elementos de navegación, indicadores clave y evolución histórica del precio SPOT.*

### 3.3. Visualización de las predicciones

![Pantalla de predicciones de GridMind AI](../../imagenes/04_mockup_predicciones.png)

*Figura 2. Propuesta de presentación de las estimaciones del modelo diario y del conjunto de modelos semanales.*

### 3.4. Organización de la interfaz

El frontal incluye los siguientes elementos de diseño:

| Elemento | Función |
|---|---|
| Menú lateral | Acceder a las secciones principales desde cualquier página. |
| Tarjetas KPI | Mostrar rápidamente valores representativos del periodo consultado. |
| Gráficos temporales | Facilitar la identificación de cambios y patrones. |
| Filtros de periodo | Consultar distintos horizontes sin introducir consultas técnicas. |
| Selectores de indicador y territorio | Explorar información concreta de forma guiada. |
| Textos explicativos | Aclarar conceptos eléctricos y limitaciones de los datos. |
| Mensajes de estado | Informar sobre cargas, errores o ausencia de resultados. |

El objetivo es mantener una identidad visual consistente y reutilizar componentes entre las distintas secciones.

## 4. Experiencia de usuario

### 4.1. Claridad y jerarquía de información

La pantalla de Inicio prioriza un número reducido de elementos: indicadores clave y evolución del precio del mercado.

Los contenidos especializados se consultan en apartados independientes. Esta organización reduce la carga visual y permite que un usuario nuevo entienda primero el estado general antes de acceder al detalle.

Las etiquetas utilizan nombres comprensibles como «Demanda real», «Precio SPOT» o «Generación eólica medida», acompañados de explicaciones cuando el concepto puede resultar ambiguo.

### 4.2. Selección de gráficos y controles

Se utilizan gráficos de líneas para representar la evolución temporal de precios, demanda y generación.

Las barras permiten comparar valores agregados entre jornadas cuando corresponde.

Los selectores de fechas, periodos, indicadores y territorios se sitúan cerca de los resultados a los que afectan, de modo que el usuario comprenda la relación entre su acción y el cambio mostrado en pantalla.

En las comparaciones geográficas se emplean series superpuestas y tablas de resumen para combinar lectura visual con valores numéricos concretos.

### 4.3. Comprensión de unidades y datos

La interfaz diferencia explícitamente entre:

- Precios mayoristas, expresados en €/MWh.
- Datos de demanda, cuando su unidad está validada.
- Generación prevista, programada y medida, que no representan exactamente el mismo concepto.
- Observaciones históricas y resultados de modelos predictivos.

No se deben realizar comparaciones directas entre indicadores con unidades, frecuencias o ámbitos geográficos incompatibles.

Cuando la unidad o el nombre de una zona no están suficientemente contrastados, la interfaz puede mostrar una advertencia o conservar el identificador original.

### 4.4. Gestión de errores y ausencia de datos

La experiencia contempla mensajes de carga mientras se consultan los datos, avisos si una consulta falla y estados informativos cuando no existen registros para la selección realizada.

Las consultas históricas extensas pueden servirse mediante agregaciones horarias para reducir el volumen de información transferida al navegador.

También se identifican fechas de última medición. Esto resulta especialmente relevante para indicadores de generación medida cuya publicación puede ser posterior al periodo al que corresponden.

El usuario debe poder distinguir entre una serie histórica no reciente, un resultado vacío y un fallo técnico.

### 4.5. Gestión de incertidumbre predictiva

Las predicciones se presentan como estimaciones, no como valores garantizados.

Se diferencian los horizontes diario y semanal porque la dificultad predictiva puede variar según la distancia temporal.

La interfaz debe incorporar advertencias comprensibles sobre el carácter experimental de los modelos, especialmente mientras se completa su evaluación cuantitativa.

Los resultados se utilizarán como apoyo a la interpretación, evitando promesas de ahorro o decisiones automáticas que no estén justificadas por las métricas obtenidas.

### 4.6. Facilidad de uso y accesibilidad

Se han utilizado controles habituales de aplicaciones web, con estados visuales identificables, etiquetas descriptivas y una estructura adaptable a diferentes tamaños de pantalla.

Como evolución del MVP, se contempla profundizar en pruebas de accesibilidad, navegación por teclado, contraste visual y usabilidad con usuarios reales.

## 5. Continuidad hacia el MVP final

### 5.1. Relación entre el frontal, los datos y los modelos

GridMind AI sigue una arquitectura que separa la obtención y almacenamiento de datos, la lógica del servidor, los modelos predictivos y la interfaz de usuario.

El flujo previsto es:

**e·sios → Scripts de descarga y tratamiento → PostgreSQL → FastAPI → React**

Para las predicciones, el flujo incorpora los modelos entrenados:

**Históricos procesados → Modelos Ridge Regression → FastAPI → Pantalla de Predicciones**

El backend proporciona endpoints para consultar series históricas, resúmenes de mercado, comparaciones territoriales y resultados predictivos.

El frontend consume estas respuestas mediante solicitudes HTTP y transforma los resultados en gráficos, tarjetas y explicaciones.

Esta separación facilita el mantenimiento y permite evolucionar los modelos sin rediseñar toda la interfaz.

### 5.2. Estado actual del prototipo

La plataforma dispone de una estructura React modular y de varias páginas de consulta y visualización.

Se han desarrollado funcionalidades de análisis histórico, exploración de indicadores, comparación geográfica y presentación de predicciones.

El sistema predictivo incluye un modelo Ridge para el horizonte diario y un conjunto de siete modelos Ridge para estimaciones semanales.

No obstante, el prototipo continúa en fase de integración y validación. La existencia de una pantalla o endpoint no implica que todas sus funcionalidades estén verificadas para un uso productivo.

### 5.3. Funcionalidades que se priorizarán para el MVP final

Se priorizarán:

1. Verificación de la estabilidad de la conexión entre React, FastAPI y PostgreSQL.
2. Evaluación de los modelos predictivos mediante métricas y comparación con referencias simples.
3. Validación de las unidades, nombres geográficos y periodos disponibles en los indicadores.
4. Mejora de los mensajes de carga, error y disponibilidad de los datos.
5. Automatización controlada de la actualización de datos y comprobación del estado del pipeline.
6. Pruebas de los principales recorridos de usuario y preparación de una demostración reproducible.

### 5.4. Mejoras futuras

Como posibles ampliaciones se consideran un asistente conversacional conectado a información real del sistema, alertas personalizadas, nuevas comparaciones territoriales, explicaciones adicionales sobre las predicciones y un estudio de usabilidad con usuarios.

Estas mejoras no son imprescindibles para demostrar el valor inicial del MVP y se mantendrán diferenciadas de las funcionalidades efectivamente implementadas y validadas.

### 5.5. Conclusión

El diseño de GridMind AI busca convertir un conjunto complejo de indicadores energéticos y resultados predictivos en una experiencia útil, comprensible y organizada.

Las decisiones de diseño se han centrado en facilitar un recorrido directo desde el acceso a la plataforma hasta la interpretación de los datos o de una predicción.

El prototipo desarrollado permite visualizar cómo será el producto final y establece una base técnica para completar su validación, automatización y evaluación.

La prioridad del MVP no es acumular funcionalidades, sino ofrecer información correctamente contextualizada que pueda ser interpretada de forma responsable por el usuario.