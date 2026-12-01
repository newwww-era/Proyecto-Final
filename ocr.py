"""Extraccion de texto de los documentos del tramite (OCR opcional)."""
import io


def extraer_texto(archivo):
    nombre = (archivo.filename or "").lower()
    datos = archivo.read()
    if nombre.endswith((".txt", ".md", ".csv")):
        return datos.decode("utf-8", errors="ignore")
    if nombre.endswith((".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp")):
        try:
            import pytesseract
            from PIL import Image
            return pytesseract.image_to_string(Image.open(io.BytesIO(datos)), lang="spa")
        except Exception:
            return ""   # OCR no instalado: el documento queda como 'desconocido' y se observa el tramite
    return ""
