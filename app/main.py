import base64
from pathlib import Path

import cv2
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .photo_count import annotate, count_photo, summarize
from .vision import MAX_PHOTO_BYTES, VisionError, decode_image, rectify

STATIC = Path(__file__).resolve().parent / 'static'

app = FastAPI(title='PillMeter')
app.mount('/assets', StaticFiles(directory=STATIC / 'assets'), name='assets')


@app.get('/', include_in_schema=False)
@app.get('/pillmeter.html', include_in_schema=False)
def halaman_utama():
    return FileResponse(STATIC / 'pillmeter.html')


@app.post('/api/uji-foto')
def hitung_foto(file: UploadFile = File(...)):
    try:
        foto = decode_image(file.file.read(MAX_PHOTO_BYTES + 1))
        bidang, kualitas = rectify(foto, {'board_profile': 'auto'})
        if kualitas['board_profile'] != 'a4_25':
            raise VisionError('Gunakan alas A4 dengan penanda ArUco 25 mm.')

        x0, y0, x1, y1 = kualitas['roi_px']
        area, bagian, _ = count_photo(bidang[y0:y1, x0:x1])
    except VisionError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    jumlah = summarize(bagian)
    berhasil, anotasi = cv2.imencode(
        '.jpg', annotate(area, bagian), [cv2.IMWRITE_JPEG_QUALITY, 90]
    )
    if not berhasil:
        raise HTTPException(status_code=500, detail='Gambar hasil gagal dibuat.')

    return {
        'counts': jumlah,
        'total': sum(jumlah.values()),
        'review_regions': sum(int(obj.review) for obj in bagian),
        'markers': len(kualitas['marker_ids']),
        'method': kualitas['homography_method'],
        'overlay_jpeg': base64.b64encode(anotasi).decode('ascii'),
    }
