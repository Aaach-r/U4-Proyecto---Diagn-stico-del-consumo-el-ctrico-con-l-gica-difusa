# Diagnóstico del Consumo Eléctrico con Lógica Difusa

**Tecnológico Nacional de México · Campus Culiacán — Inteligencia Artificial (Unidad 4)**

Aplicación local que pronostica el consumo eléctrico agregado de electrodomésticos para los próximos 10 minutos mediante el modelo preentrenado **Chronos-Bolt Tiny**, determina una prioridad de verificación en escala `0–100` con un **sistema difuso Sugeno de orden cero**, y genera recomendaciones de ahorro respaldadas por publicaciones oficiales de la **Comisión Federal de Electricidad (CFE)**.

---

## Enlaces oficiales a datos, modelo y fuentes

| Recurso | Descripción | Enlace |
|---|---|---|
| **Chronos-Bolt Tiny** | Modelo preentrenado de pronóstico probabilístico (`P10`, `P50`, `P90`) | https://huggingface.co/amazon/chronos-bolt-tiny |
| **Smart Home Appliance Energy Prediction** | Histórico de lecturas observadas (`date` y `Appliances`, partición `train`) | https://huggingface.co/datasets/hoangbang/smart-home-energy-prediction |
| **Ficha original UCI** | Documentación del conjunto *Appliances Energy Prediction* (Wh cada 10 min) | https://archive.ics.uci.edu/dataset/374/appliances-energy-prediction |
| **Somos más que ahorro (CFE, 2024)** | Guía de consumo responsable (aparatos electrónicos, aire acondicionado e iluminación) | https://app.cfe.mx/Libros/LIBRO_Somos_mas_que_ahorro.pdf |
| **¡Y se hizo la luz! (CFE, 2023)** | Hábitos de ahorro y uso cotidiano de aparatos (páginas impresas 110 y 111) | https://app.cfe.mx/Libros/LIBRO_se_hizo_la_luz.pdf |

---

## Estructura del repositorio

```text
├── app.py                                   # Aplicación interactiva en Streamlit
├── iniciar_app.bat                          # Acceso directo en Windows para abrir la aplicación
├── requirements.txt                         # Dependencias de Python
├── README.md                                # Documentación e instrucciones de ejecución
├── data/
│   └── appliances_train.csv                 # Partición train descargada (date, Appliances)
├── scripts/
│   ├── descargar_recursos.py                # Descarga dataset HF y modelo Chronos-Bolt Tiny localmente
│   └── ejecutar_pruebas.py                  # Ejecuta H1–H3, C1–C5, C6 (traslape) y genera gráficas/logs
├── src/
│   ├── config.py                            # Constantes, enlaces y definición de cortes históricos
│   ├── data_loader.py                       # Ordenamiento cronológico, continuidad de 144 lecturas y mediana 14d
│   ├── forecaster.py                        # Envoltorio local de Chronos-Bolt Tiny (P10, P50, P90)
│   ├── fuzzy_sugeno.py                      # Funciones de pertenencia, 9 reglas Sugeno orden cero y traza
│   ├── cfe_rules.py                         # 6 reglas CFE (activación gradual, desconocidos y ordenamiento)
│   ├── diagnostic.py                        # Pipeline integral y escenarios controlados C1–C6
│   └── plotting.py                          # Gráficas de pertenencia, superficie Sugeno y cortes históricos
├── tests/
│   └── test_sistema.py                      # Pruebas unitarias y verificación matemática (pytest)
└── evidencias/
    ├── graficas/                            # Gráficas generadas de diseño y pruebas
    ├── capturas/                            # Capturas de la aplicación en ejecución
    ├── registros_ejecucion.txt              # Registro textual completo de las pruebas
    └── resultados_pruebas.json              # Resultados estructurados en JSON
```

---

## Requisitos e instalación local

Se recomienda **Python 3.11** (compatible con `torch` y `chronos-forecasting`).

### 1. Crear y activar el entorno virtual

Con `uv` (recomendado):

```powershell
uv venv --python 3.11 .venv
.venv\Scripts\activate
uv pip install -r requirements.txt
```

O con `python` / `pip` estándar:

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Descargar el conjunto de datos y el modelo localmente

```powershell
python scripts/descargar_recursos.py
```

Este comando descarga la partición `train` de `hoangbang/smart-home-energy-prediction` en `data/appliances_train.csv` (15,882 lecturas cada 10 minutos, del `11/01/2016 17:00` al `30/04/2016 23:50`) y guarda en caché local el modelo `amazon/chronos-bolt-tiny` para inferencia sin conexión.

---

## Ejecución de la aplicación y pruebas

### Iniciar la aplicación interactiva (Streamlit)

Puedes abrir la aplicación de cualquiera de estas tres formas:

```powershell
# Opción 1: comando oficial de Streamlit
.venv\Scripts\streamlit.exe run app.py

# Opción 2: directamente con Python (relanza Streamlit automáticamente y abre el navegador)
.venv\Scripts\python.exe app.py

# Opción 3: doble clic en Windows
iniciar_app.bat
```

La aplicación incluye tres pestañas:
1. **Pronóstico histórico (H1–H3 y libre):** ejecuta Chronos-Bolt Tiny sobre los cortes oficiales o cualquier fecha del histórico, muestra la mediana habitual de 14 días, la prioridad Sugeno, la comparación posterior contra la lectura real y las recomendaciones CFE.
2. **Pruebas controladas (C1–C5 y traslape C6):** permite cargar y verificar directamente cada caso de la sección 6.2, comprobar el cambio entre C2 y C4 ante datos desconocidos, el manejo de referencia faltante (C5) y la comprobación manual en la zona de traslape (C6).
3. **Diseño difuso y catálogo CFE:** despliega las funciones de pertenencia, la matriz de 9 reglas Sugeno, la superficie de decisión y el registro completo de reglas respaldadas por la CFE.

### Reproducir todas las pruebas y generar evidencias

```powershell
python scripts/ejecutar_pruebas.py
```

### Ejecutar las pruebas unitarias

```powershell
pytest -v tests/test_sistema.py
```

---

## Resumen del diseño técnico

- **Entradas difusas:**
  - $\text{Exceso (\%)} = \max\left(0, \frac{P_{50} - \text{referencia}}{\text{referencia}} \times 100\right)$
  - $\text{Amplitud relativa (\%)} = \frac{P_{90} - P_{10}}{\text{referencia}} \times 100$
- **Partición difusa (hombros abiertos, cobertura total en $[0, \infty)$):**
  - Exceso: `bajo` $(-\infty, 0, 10, 30)$, `medio` $(10, 30, 50, 75)$, `alto` $(50, 75, +\infty, +\infty)$.
  - Amplitud: `estrecha` $(-\infty, 0, 30, 55)$, `media` $(30, 55, 75, 100)$, `amplia` $(75, 100, +\infty, +\infty)$.
- **Inferencia Sugeno de orden cero:** fuerza de activación con $\min$ y salida por promedio ponderado $\frac{\sum w_i z_i}{\sum w_i}$.
- **Escala de prioridad (`0–100`):** Baja `[0, 35)`, Media `[35, 70)`, Alta `[70, 100]`.
- **Reglas CFE:** 6 reglas evaluables (`CFE-AC-01`, `CFE-AC-02`, `CFE-AC-03`, `CFE-ILU-01`, `CFE-ELE-01`, `CFE-REF-01`), incluyendo 4 con activación gradual, manejo explícito de datos desconocidos y aclaración de que atribuir consumo a un aparato requiere submedición.
