
import os
import re
from datetime import datetime
from PIL import Image
import piexif
import shutil


def procesar_imagenes(carpeta_origen, carpeta_destino, log_callback=None, progress_callback=None):
    patron = re.compile(r"(IMG)-(\d{8})-WA\d+", re.IGNORECASE)

    # Carpetas de clasificación
    carpeta_con_fecha = os.path.join(carpeta_destino, "Con fecha")
    carpeta_sin_fecha = os.path.join(carpeta_destino, "Sin fecha")

    archivos = [
        f for f in os.listdir(carpeta_origen)
        if os.path.isfile(os.path.join(carpeta_origen, f))
    ]

    total = len(archivos)

    os.makedirs(carpeta_con_fecha, exist_ok=True)
    os.makedirs(carpeta_sin_fecha, exist_ok=True)

    # Contadores para el resumen final
    resultado = {
        "total": total,
        "fecha_existente": 0,
        "fecha_recuperada": 0,
        "sin_fecha": 0,
        "errores": 0
    }

    procesados = 0

    for archivo in archivos:
        ruta_origen = os.path.join(carpeta_origen, archivo)

        # Por defecto, los archivos se clasifican sin fecha
        ruta_destino = os.path.join(carpeta_sin_fecha, archivo)

        try:
            if archivo.lower().endswith((".jpg", ".jpeg")):
                with Image.open(ruta_origen) as imagen:
                    exif_bytes = imagen.info.get("exif", None)

                    # 1. Si ya tiene DateTimeOriginal, conservarla
                    if exif_bytes:
                        exif_dict = piexif.load(exif_bytes)

                        if piexif.ExifIFD.DateTimeOriginal in exif_dict["Exif"]:
                            ruta_destino = os.path.join(carpeta_con_fecha, archivo)
                            shutil.copy2(ruta_origen, ruta_destino)

                            resultado["fecha_existente"] += 1

                            if log_callback:
                                log_callback(f"⏭️ {archivo} (ya tiene fecha)")

                            continue

                    # 2. Intentar extraer fecha del nombre
                    match = patron.search(archivo)

                    if match:
                        fecha_str = match.group(2)
                        fecha = datetime.strptime(fecha_str, "%Y%m%d")
                        fecha_exif = fecha.strftime("%Y:%m:%d 12:00:00")

                        exif_dict = {
                            "0th": {},
                            "Exif": {
                                piexif.ExifIFD.DateTimeOriginal: fecha_exif,
                                piexif.ExifIFD.DateTimeDigitized: fecha_exif,
                            },
                            "1st": {},
                            "thumbnail": None,
                        }

                        exif_bytes = piexif.dump(exif_dict)

                        ruta_destino = os.path.join(carpeta_con_fecha, archivo)
                        imagen.save(ruta_destino, exif=exif_bytes)

                        resultado["fecha_recuperada"] += 1

                        if log_callback:
                            log_callback(f"✅ {archivo} (fecha recuperada)")

                    else:
                        shutil.copy2(ruta_origen, ruta_destino)
                        resultado["sin_fecha"] += 1

                        if log_callback:
                            log_callback(f"⚠️ {archivo} (sin fecha recuperable)")

            else:
                # Otros formatos → copiar a Sin fecha
                shutil.copy2(ruta_origen, ruta_destino)
                resultado["sin_fecha"] += 1

                if log_callback:
                    log_callback(f"📄 {archivo} (formato no procesado)")

        except Exception as e:
            resultado["errores"] += 1

            if log_callback:
                log_callback(f"❌ {archivo} → {e}")

        finally:
            procesados += 1

            if progress_callback and total > 0:
                progreso = int((procesados / total) * 100)
                progress_callback(progreso)

    return resultado