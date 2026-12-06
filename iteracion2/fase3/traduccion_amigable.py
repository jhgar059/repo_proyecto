"""traduccion_amigable.py - Capa de traducción de las explicaciones SHAP a lenguaje sencillo.

La genera la Fase 3 del notebook (fase3/traduccion_amigable.py) y app_malware.py la incluye
tal cual, para que la aplicación siga siendo un módulo autocontenido.

Idea: SHAP entrega, por archivo, un número por característica (cuánto empujó la decisión hacia
"malicioso" o hacia "benigno"). Esta capa convierte cada uno de esos números en:
  - un nombre corto en español (para la tabla y la gráfica),
  - una observación sobre el archivo concreto, escrita a partir del valor real de la
    característica ("no tiene firma digital", "es una biblioteca (DLL)"),
  - el efecto en palabras ("esto hizo desconfiar mucho al sistema"),
  - y el término del glosario que ayuda a entenderla.
Las frases describen lo que el extractor midió en el archivo y la dirección que SHAP calculó; no
afirman nada que no esté en los datos. Hay ficha propia para las 15 características de la
iteración 1 y para las interpretables que se sumaron en la iteración 2 (K = 50); las demás (huellas
numéricas de importaciones y secciones, histogramas de bytes) se describen con una frase por tipo y,
si no encajan en ninguno, con una traducción genérica por grupo.
"""
import datetime as _dt

GLOSARIO = {
    "firma digital": ("Sello electrónico que el fabricante pone a su programa y que Windows puede comprobar. Mucho software "
                      "legítimo lo trae; un programa sin firma no es necesariamente peligroso, pero da menos garantías."),
    "biblioteca (DLL)": ("Archivo con funciones que otros programas usan; no se abre solo. Un programa (.exe) sí se ejecuta "
                         "directamente."),
    "entropía": ("Medida de qué tan 'desordenados' están los datos. Es alta cuando el contenido está comprimido o cifrado, "
                 "algo que el malware usa para esconder su código, aunque algunos programas legítimos también lo hacen."),
    "encabezado": ("La 'ficha técnica' que todo programa de Windows lleva al inicio del archivo: dice qué tipo de archivo es, "
                   "cómo está organizado y qué protecciones usa."),
    "protecciones del sistema (ASLR/DEP)": ("Opciones que los programas activan al compilarse para que Windows los proteja mejor "
                                            "contra ataques. Los programas hechos con herramientas modernas suelen tenerlas."),
    "sección": ("Cada una de las partes en que se divide un programa (código, datos, recursos). Cada parte tiene permisos: "
                "leerse, escribirse o ejecutarse."),
    "datos añadidos (overlay)": ("Información pegada al final del archivo, después de las partes normales del programa. Algunos "
                                  "instaladores la usan; el malware también la usa para esconder contenido."),
    "exportaciones": "Funciones que un archivo ofrece a otros programas. Es típico de las bibliotecas (DLL).",
    "reubicaciones": ("Tabla que permite a Windows cargar el programa en distintas posiciones de la memoria; los programas "
                      "modernos suelen incluirla."),
    "programa empaquetado": ("Programa comprimido o cifrado que se 'desempaca' solo al ejecutarse. Algunos programas legítimos "
                             "lo hacen para ocupar menos espacio; el malware lo usa para que no se vea su código."),
    "información de depuración": ("Datos que deja el compilador para que los programadores puedan revisar errores. Es habitual "
                                  "en software hecho con herramientas estándar."),
    "huella numérica (hashing)": ("Técnica del extractor para resumir listas largas (por ejemplo, los nombres de todas las "
                                  "funciones que usa un programa) en un número fijo de casillas: cada nombre cae en una casilla "
                                  "según una fórmula, y varias pueden compartir la misma."),
}

GRUPOS_CORTOS = {
    "general": "Información general", "histogram": "Distribución de bytes", "byteentropy": "Contenido comprimido o cifrado",
    "strings": "Textos dentro del archivo", "header": "Encabezado del archivo", "section": "Partes del archivo",
    "imports": "Funciones del sistema que usa", "exports": "Funciones que ofrece", "datadirectories": "Estructura interna",
    "richheader": "Herramientas con que se compiló", "authenticode": "Firma digital", "pefilewarnings": "Anomalías de formato",
}
TERMINO_POR_GRUPO = {
    "byteentropy": "entropía", "header": "encabezado", "section": "sección", "exports": "exportaciones",
    "datadirectories": "reubicaciones", "authenticode": "firma digital", "pefilewarnings": "encabezado",
}


def _fecha(ts):
    try:
        return _dt.datetime.utcfromtimestamp(float(ts)).strftime("%d/%m/%Y")
    except (OverflowError, OSError, ValueError):
        return "fecha no válida"


def _si(x):
    return float(x) >= 0.5


def _nivel_entropia(x):
    x = float(x)
    return ("muy desordenado: parece comprimido o cifrado" if x >= 7 else "medianamente desordenado" if x >= 5
            else "poco desordenado")


def _pct(x):
    p = 100 * float(x)
    return "menos del 0,1 %" if 0 < p < 0.1 else f"{p:.1f} %".replace(".", ",")


# Características seleccionadas en la corrida 1 (clave = nombre legible del diccionario de datos).
# "nombre": etiqueta corta para tabla y gráfica; "termino": entrada del glosario; "observacion": frase según el valor crudo.
CARACTERISTICAS = {
    "header.characteristics.DLL": {
        "nombre": "Tipo de archivo (programa o biblioteca)", "termino": "biblioteca (DLL)",
        "observacion": lambda x: ("Es una biblioteca (DLL): un archivo que otros programas usan y que no se abre solo."
                                  if _si(x) else "Es un programa ejecutable (.exe), no una biblioteca (DLL)."),
    },
    "authenticode.latest_signing_time": {
        "nombre": "Firma digital (fecha de la firma)", "termino": "firma digital",
        "observacion": lambda x: (f"Tiene firma digital con sello de fecha del {_fecha(x)}."
                                  if float(x) > 0 else "No tiene firma digital (o su firma no tiene sello de fecha)."),
    },
    "authenticode.chain_max_depth": {
        "nombre": "Firma digital (certificados que la respaldan)", "termino": "firma digital",
        "observacion": lambda x: (f"Su firma digital está respaldada por una cadena de {int(round(float(x)))} certificado(s)."
                                  if float(x) > 0 else "No tiene certificados de firma digital."),
    },
    "authenticode.empty_program_name": {
        "nombre": "Firma digital (nombre del programa)", "termino": "firma digital",
        "observacion": lambda x: ("Está firmado, pero la firma no indica el nombre del programa."
                                  if _si(x) else "Si tiene firma digital, esta indica el nombre del programa."),
    },
    "exports.has_exports": {
        "nombre": "Funciones que ofrece a otros programas", "termino": "exportaciones",
        "observacion": lambda x: ("Ofrece funciones a otros programas (tiene exportaciones), como suelen hacerlo las bibliotecas."
                                  if _si(x) else "No ofrece funciones a otros programas (no tiene exportaciones)."),
    },
    "pefilewarnings.w67_Suspicious flags set for section": {
        "nombre": "Una parte se puede modificar y ejecutar a la vez", "termino": "sección",
        "observacion": lambda x: ("Una de sus partes está marcada para poder modificarse y ejecutarse al mismo tiempo, algo poco "
                                  "habitual en programas normales y típico de código empaquetado."
                                  if _si(x) else "Ninguna de sus partes está marcada para modificarse y ejecutarse a la vez, como es normal."),
    },
    "pefilewarnings.w66_SizeOfHeaders is smaller than AddressOfE": {
        "nombre": "Punto de arranque en un lugar anómalo", "termino": "encabezado",
        "observacion": lambda x: ("El punto donde arranca el programa está dentro de la zona del encabezado: una estructura anómala "
                                  "que Windows 8 o posterior no ejecuta."
                                  if _si(x) else "El punto de arranque del programa está donde debe estar (fuera del encabezado)."),
    },
    "datadirectories.has_relocs": {
        "nombre": "Tabla de reubicaciones", "termino": "reubicaciones",
        "observacion": lambda x: ("Incluye tabla de reubicaciones: puede cargarse en distintas posiciones de memoria, como los programas modernos."
                                  if _si(x) else "No incluye tabla de reubicaciones."),
    },
    "header.dll_characteristics.DYNAMIC_BASE": {
        "nombre": "Protección ASLR (posición aleatoria en memoria)", "termino": "protecciones del sistema (ASLR/DEP)",
        "observacion": lambda x: ("Tiene activada la protección ASLR, habitual en programas compilados con herramientas modernas."
                                  if _si(x) else "No tiene activada la protección ASLR."),
    },
    "header.dll_characteristics.NX_COMPAT": {
        "nombre": "Protección DEP (no ejecutar datos)", "termino": "protecciones del sistema (ASLR/DEP)",
        "observacion": lambda x: ("Tiene activada la protección DEP, habitual en programas compilados con herramientas modernas."
                                  if _si(x) else "No tiene activada la protección DEP."),
    },
    "header.dll_characteristics.TERMINAL_SERVER_AWARE": {
        "nombre": "Compatibilidad con escritorio remoto", "termino": "encabezado",
        "observacion": lambda x: ("Declara compatibilidad con sesiones de escritorio remoto, una marca típica de programas compilados con herramientas modernas."
                                  if _si(x) else "No declara compatibilidad con sesiones de escritorio remoto."),
    },
    "header.characteristics.RELOCS_STRIPPED": {
        "nombre": "Información de reubicación eliminada", "termino": "reubicaciones",
        "observacion": lambda x: ("Se le quitó la información de reubicación: solo puede cargarse en una posición fija de memoria."
                                  if _si(x) else "Conserva la información de reubicación."),
    },
    "header.characteristics.LINE_NUMS_STRIPPED": {
        "nombre": "Marca antigua del compilador (números de línea)", "termino": "encabezado",
        "observacion": lambda x: ("Lleva la marca de 'números de línea eliminados', propia de compiladores antiguos."
                                  if _si(x) else "No lleva la marca de 'números de línea eliminados'."),
    },
    "section.overlay.entropy": {
        "nombre": "Datos añadidos al final del archivo", "termino": "datos añadidos (overlay)",
        "observacion": lambda x: ((f"Tiene datos añadidos al final del archivo, {'muy desordenados: parecen comprimidos o cifrados' if float(x) >= 7 else 'medianamente desordenados' if float(x) >= 5 else 'poco desordenados'} "
                                   f"(entropía {float(x):.1f} de 8).")
                                  if float(x) > 0 else "No tiene datos añadidos al final del archivo."),
    },
    "byteentropy.entropia15_byte15": {
        "nombre": "Contenido que parece comprimido o cifrado", "termino": "entropía",
        "observacion": lambda x: (f"Alrededor del {100 * float(x):.0f} % de su contenido se ve muy desordenado, como pasa con datos comprimidos o cifrados."
                                  if float(x) > 0.005 else "Casi nada de su contenido se ve comprimido o cifrado."),
    },
    # ---- Agregadas en la iteración 2 (K = 50): características interpretables que entraron al subconjunto ----
    "section.overlay.size_ratio": {
        "nombre": "Tamaño de los datos añadidos al final", "termino": "datos añadidos (overlay)",
        "observacion": lambda x: (f"Los datos añadidos al final ocupan el {_pct(x)} del archivo."
                                  if float(x) > 0 else "No tiene datos añadidos al final del archivo."),
    },
    "header.dll_characteristics.NO_SEH": {
        "nombre": "Marca NO_SEH (sin manejo de errores SEH)", "termino": "encabezado",
        "observacion": lambda x: ("El encabezado declara que no usa el manejo estructurado de errores de Windows (marca NO_SEH)."
                                  if _si(x) else "El encabezado no lleva la marca NO_SEH."),
    },
    "header.dll_characteristics.GUARD_CF": {
        "nombre": "Protección CFG (control del flujo)", "termino": "protecciones del sistema (ASLR/DEP)",
        "observacion": lambda x: ("Tiene activada la protección CFG (Control Flow Guard), propia de programas compilados con herramientas recientes."
                                  if _si(x) else "No tiene activada la protección CFG (Control Flow Guard)."),
    },
    "header.characteristics.32BIT_MACHINE": {
        "nombre": "Marca de programa de 32 bits", "termino": "encabezado",
        "observacion": lambda x: ("El encabezado lo marca como programa para equipos de 32 bits."
                                  if _si(x) else "El encabezado no lo marca como programa de 32 bits."),
    },
    "header.optional.minor_linker_version": {
        "nombre": "Versión de la herramienta que lo armó", "termino": "encabezado",
        "observacion": lambda x: f"El encabezado indica la versión menor {int(round(float(x)))} del enlazador (la herramienta que arma el programa).",
    },
    "authenticode.num_certs": {
        "nombre": "Firma digital (bloques de firma)", "termino": "firma digital",
        "observacion": lambda x: (f"Contiene {int(round(float(x)))} bloque(s) de firma digital."
                                  if int(round(float(x))) > 0 else "No contiene firma digital."),
    },
    "authenticode.self_signed": {
        "nombre": "Firma digital autofirmada", "termino": "firma digital",
        "observacion": lambda x: ("Su firma usa un certificado autofirmado (lo emitió el mismo que firma), así que ninguna entidad reconocida la respalda."
                                  if _si(x) else "Su firma no usa certificados autofirmados (o no tiene firma)."),
    },
    "datadirectories.SECURITY.size": {
        "nombre": "Espacio reservado para la firma digital", "termino": "firma digital",
        "observacion": lambda x: (f"Reserva unos {max(1, int(round(float(x) / 1024)))} KB para la firma digital."
                                  if float(x) > 0 else "No reserva espacio para una firma digital."),
    },
    "datadirectories.DEBUG.size": {
        "nombre": "Información de depuración", "termino": "información de depuración",
        "observacion": lambda x: ("Incluye información de depuración, la que suelen dejar los compiladores al generar el programa."
                                  if float(x) > 0 else "No incluye información de depuración."),
    },
    "pefilewarnings.w40_Imported symbols contain entries typical": {
        "nombre": "Funciones importadas típicas de programas empaquetados", "termino": "programa empaquetado",
        "observacion": lambda x: ("Las funciones del sistema que importa son las típicas de programas empaquetados (comprimidos o cifrados para ocultar su código)."
                                  if _si(x) else "Sus funciones importadas no tienen el patrón típico de los programas empaquetados."),
    },
    "pefilewarnings.n_warnings": {
        "nombre": "Anomalías de formato detectadas", "termino": "encabezado",
        "observacion": lambda x: (f"El lector de formato encontró {int(round(float(x)))} anomalía(s) en la estructura del archivo."
                                  if int(round(float(x))) > 0 else "El lector de formato no encontró anomalías en la estructura del archivo."),
    },
    "section.max_entropy": {
        "nombre": "Parte más desordenada del archivo", "termino": "entropía",
        "observacion": lambda x: f"Su parte más desordenada tiene entropía {float(x):.1f} de 8: {_nivel_entropia(x)}.",
    },
    "general.entropy": {
        "nombre": "Desorden del archivo completo", "termino": "entropía",
        "observacion": lambda x: f"El archivo completo tiene entropía {float(x):.1f} de 8: {_nivel_entropia(x)}.",
    },
    "section.n_w": {
        "nombre": "Partes que se pueden modificar", "termino": "sección",
        "observacion": lambda x: (f"Tiene {int(round(float(x)))} parte(s) marcadas para poder modificarse (escribirse) mientras se ejecuta."
                                  if int(round(float(x))) > 0 else "Ninguna de sus partes está marcada para modificarse mientras se ejecuta."),
    },
    "strings.entropy": {
        "nombre": "Variedad de los textos internos", "termino": "entropía",
        "observacion": lambda x: (f"Los textos legibles que contiene tienen entropía {float(x):.1f}: mientras más alta, más variados o aleatorios son sus caracteres."),
    },
}


def _por_patron(nombre_legible, valor):
    """Frase por tipo para las características que no tienen ficha propia pero sí un formato reconocible."""
    import re
    x = float(valor)
    m = re.fullmatch(r"imports\.(func|lib)_hash_(\d+)", nombre_legible)
    if m:
        que = "funciones" if m.group(1) == "func" else "bibliotecas"
        casilla = int(m.group(2))
        return (f"Funciones del sistema que usa (casilla {casilla})",
                (f"Usa {que} del sistema que caen en la casilla n.º {casilla} de su huella numérica." if x != 0
                 else f"No usa {que} del sistema que caigan en la casilla n.º {casilla} de su huella numérica."),
                "huella numérica (hashing)")
    m = re.fullmatch(r"section\.(entry|props|entropy|name|size|vsize)_hash_(\d+)", nombre_legible)
    if m:
        casilla = int(m.group(2))
        return (f"Partes del archivo (casilla {casilla})",
                f"Una medida resumida de sus partes (casilla n.º {casilla} de su huella numérica) vale {x:g}.",
                "huella numérica (hashing)")
    m = re.fullmatch(r"histogram\.byte_0x([0-9A-Fa-f]{2})", nombre_legible)
    if m:
        return (f"Frecuencia del byte 0x{m.group(1).upper()}",
                f"El byte 0x{m.group(1).upper()} representa el {_pct(x)} del contenido del archivo.", None)
    m = re.fullmatch(r"byteentropy\.entropia(\d+)_byte(\d+)", nombre_legible)
    if m:
        nivel = int(m.group(1))
        texto = "muy alto" if nivel >= 13 else "alto" if nivel >= 10 else "medio" if nivel >= 6 else "bajo"
        return (f"Contenido con desorden {texto} (franja {nivel} de 15)",
                f"El {_pct(x)} de su contenido tiene un nivel de desorden {texto} (franja {nivel} de 15).", "entropía")
    m = re.fullmatch(r"strings\.printabledist_\d+_(.+)", nombre_legible)
    if m:
        car = m.group(1)
        return (f"Frecuencia del carácter {car} en sus textos",
                f"El carácter {car} es el {_pct(x)} de los caracteres de los textos que contiene.", None)
    return None


def describir_caracteristica(nombre_legible, grupo, valor):
    """Devuelve (nombre_corto, observacion, termino) para cualquier característica, conocida o no."""
    ficha = CARACTERISTICAS.get(nombre_legible)
    if ficha is not None:
        return ficha["nombre"], ficha["observacion"](valor), ficha["termino"]
    por_patron = _por_patron(nombre_legible, valor)
    if por_patron is not None:
        return por_patron
    detalle = nombre_legible.split(".", 1)[-1] if "." in nombre_legible else nombre_legible
    nombre_corto = f"{GRUPOS_CORTOS.get(grupo, grupo)}: {detalle[:28]}"
    observacion = f"El dato '{detalle}' (grupo: {GRUPOS_CORTOS.get(grupo, grupo).lower()}) tiene el valor {float(valor):g}."
    return nombre_corto, observacion, TERMINO_POR_GRUPO.get(grupo)


def _peso(contribucion, maximo):
    """Peso relativo del factor frente al mayor del mismo archivo, en palabras (no depende de la escala de SHAP)."""
    r = abs(contribucion) / maximo if maximo > 0 else 0.0
    return "mucho" if r >= 0.66 else "un poco" if r >= 0.33 else "ligeramente"


def traducir(columnas, nombres, grupos, valores_crudos, contribuciones, top_n=5):
    """Convierte el vector SHAP de UN archivo en factores explicados en lenguaje sencillo.

    columnas / nombres / grupos: listas paralelas (p. ej. 'f739', 'header.characteristics.DLL', 'header');
    valores_crudos: valores de las características sin escalar; contribuciones: valores SHAP del archivo.
    Devuelve una lista de diccionarios ordenada por |SHAP| (máximo top_n)."""
    orden = [int(i) for i in sorted(range(len(contribuciones)), key=lambda i: -abs(contribuciones[i])) if abs(contribuciones[i]) > 1e-6][:top_n]
    maximo = max((abs(contribuciones[i]) for i in orden), default=0.0)
    factores = []
    for i in orden:
        nombre_corto, observacion, termino = describir_caracteristica(nombres[i], grupos[i], valores_crudos[i])
        hacia_malware = contribuciones[i] > 0
        peso = _peso(contribuciones[i], maximo)
        efecto_corto = "hace desconfiar" if hacia_malware else "hace confiar"
        explicacion = f"{observacion} Para el sistema, esto {'aumentó' if hacia_malware else 'redujo'} la sospecha {peso}."
        factores.append({
            "caracteristica": columnas[i], "nombre": nombres[i], "grupo": grupos[i],
            "valor": float(valores_crudos[i]), "aporte_shap": round(float(contribuciones[i]), 4),
            "efecto": "aumenta la sospecha" if hacia_malware else "reduce la sospecha",   # compatibilidad con la versión anterior
            "nombre_amigable": nombre_corto, "observacion": observacion, "efecto_corto": efecto_corto,
            "peso": peso, "termino": termino, "explicacion": explicacion,
        })
    return factores


def glosario_para(factores):
    """Entradas del glosario que corresponden a los factores mostrados (sin repetir, en orden de aparición)."""
    vistos, salida = set(), []
    for f in factores:
        t = f.get("termino")
        if t and t in GLOSARIO and t not in vistos:
            vistos.add(t)
            salida.append((t, GLOSARIO[t]))
    return salida


def frases(factores):
    """Solo las frases, para registros de texto (muestra explicada, ejemplos del documento)."""
    if not factores:
        return ["Ninguna característica individual domina la decisión: el sistema combinó pequeñas señales de muchas variables."]
    return [f["explicacion"] for f in factores]
