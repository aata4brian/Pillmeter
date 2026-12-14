"""Koreksi perspektif alas dan acuan warna untuk foto obat."""

import io

import cv2
import numpy as np
from PIL import Image, ImageOps

from .boards import BOARDS, print_scale

PIXELS_PER_MM = 8
MAX_PHOTO_BYTES = 25 * 1024 * 1024


class VisionError(ValueError):
    def __init__(self, message, quality=None):
        super().__init__(message)
        self.quality = quality or {}


def decode_image(data):
    if len(data) > MAX_PHOTO_BYTES:
        raise VisionError('Foto maksimal 25 MB.')
    try:
        with Image.open(io.BytesIO(data)) as im:
            if im.width * im.height > 28_000_000:
                raise VisionError('Resolusi maksimal 28 megapiksel. Perkecil foto terlebih dahulu.')
            image = np.array(ImageOps.exif_transpose(im).convert('RGB'))
    except VisionError:
        raise
    except Exception as e:
        raise VisionError('Berkas harus berupa foto JPG, PNG, atau WebP yang valid.') from e
    if min(image.shape[:2]) < 300:
        raise VisionError('Foto terlalu kecil. Gunakan sisi terpendek minimal 300 piksel.')
    return cv2.cvtColor(image, cv2.COLOR_RGB2BGR)


def find_markers(image, dictionary_name):
    params = cv2.aruco.DetectorParameters()
    params.cornerRefinementMethod = cv2.aruco.CORNER_REFINE_SUBPIX
    dictionary = cv2.aruco.getPredefinedDictionary(getattr(cv2.aruco, dictionary_name))
    detector = cv2.aruco.ArucoDetector(dictionary, params)
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    scale = min(1, 2000 / max(gray.shape))
    working = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA) if scale < 1 else gray
    corners, ids, _ = detector.detectMarkers(working)
    found = {}
    duplicates = set()
    if ids is not None:
        for corner, mid in zip(corners, ids.ravel()):
            mid = int(mid)
            if mid not in range(4):
                continue
            if mid in found:
                duplicates.add(mid)
            pts = corner.reshape(4, 2)
            found[mid] = (pts + .5) / scale - .5
    return found, duplicates


def fit_board(found, board, scale):
    source = np.concatenate([found[mid] for mid in sorted(found)]).astype(np.float32)
    m = board.marker
    target = np.concatenate([np.array(board.positions[mid], np.float32) +
                             [[0, 0], [m, 0], [m, m], [0, m]] for mid in sorted(found)])
    # Ukur galat di bidang alas yang ukurannya sudah diketahui.
    matrix, _ = cv2.findHomography(source, target * PIXELS_PER_MM, cv2.RANSAC, 2.5)
    if matrix is None or not np.isfinite(matrix).all():
        return None
    def measure(homography, method):
        predicted = cv2.perspectiveTransform(source[None], homography)[0] / PIXELS_PER_MM
        errors = np.linalg.norm(predicted - target, axis=1)
        rms = float(np.sqrt(np.mean(errors ** 2)))
        maximum = float(errors.max())
        return {
            'matrix': np.diag([*scale, 1]) @ homography, 'rms': rms, 'max': maximum,
            'median_px_at_3ppm': float(np.median(errors) * 3),
            'valid': rms <= .8 and maximum <= 1.5, 'method': method,
        }

    result = measure(matrix, 'ransac')
    if result['valid'] or set(found) != {0, 1, 2, 3}:
        return result

    # Kalau keempat penanda membentuk bidang yang wajar, coba pakai semua sudut.
    centers = source.reshape(4, 4, 2).mean(axis=1)
    if not cv2.isContourConvex(centers):
        return result
    alternate, _ = cv2.findHomography(source, target * PIXELS_PER_MM, 0)
    if alternate is not None and np.isfinite(alternate).all():
        alternate_result = measure(alternate, 'all_corners')
        if alternate_result['valid']:
            return alternate_result
    return result


def rectify(image, settings, calibration=None):
    manual = settings.get('board_profile', 'legacy')
    keys = tuple(BOARDS) if manual == 'auto' else (manual,)
    calibrated = calibration is not None
    if calibrated:
        h, w = image.shape[:2]
        cw, ch = calibration['image_size']
        if abs(w / h - cw / ch) > .015:
            raise VisionError('Rasio foto berbeda dari kalibrasi kamera. Gunakan kamera dan orientasi yang sama.')
        k = np.array(calibration['camera_matrix'], dtype=float)
        k[0] *= w / cw
        k[1] *= h / ch
        image = cv2.undistort(image, k, np.array(calibration['dist_coeffs']))
    detected = {name: find_markers(image, name) for name in dict.fromkeys(BOARDS[key].dictionary for key in keys)}
    found, _ = max(detected.values(), key=lambda pair: len(pair[0]))
    detail = {'marker_ids': sorted(found), 'board_candidates': {}, 'geometry_valid': False,
              'marker_corners_px': {mid: pts.tolist() for mid, pts in found.items()}}
    if not found:
        raise VisionError('ArUco alas tidak terbaca. Pastikan kamera melihat sudut alas dan profil yang dipilih sesuai.', detail)
    if len(found) < 3:
        raise VisionError(f'{len(found)}/4 penanda terbaca. Koreksi perspektif membutuhkan minimal 3 marker.', detail)
    candidates = []
    for key in keys:
        board = BOARDS[key]
        marks, duplicates = detected[board.dictionary]
        if len(marks) < 3 or duplicates:
            continue
        model = fit_board(marks, board, print_scale(settings, key))
        if model is not None:
            detail['board_candidates'][key] = {k: v for k, v in model.items() if k != 'matrix'}
            if model['valid']:
                candidates.append((key, model, marks))
    if not candidates:
        if any(duplicates for _, duplicates in detected.values()):
            raise VisionError('Ada ID ArUco duplikat. Gunakan satu alas dengan ID 0–3.', detail)
        raise VisionError(f'{len(found)}/4 penanda terbaca, tetapi geometri tidak sesuai profil alas atau terlalu terdistorsi.', detail)
    candidates.sort(key=lambda row: (-len(row[2]), row[1]['rms']))
    key, model, found = candidates[0]
    if len(candidates) > 1 and len(found) == len(candidates[1][2]) and candidates[1][1]['rms'] - model['rms'] < .2:
        raise VisionError('Beberapa profil alas sama-sama cocok. Pilih profil alas secara manual.', detail)
    detail.update(board_profile=key, marker_ids=sorted(found),
                  marker_corners_px={mid: pts.tolist() for mid, pts in found.items()})
    side_pixels = [float(np.linalg.norm(c - np.roll(c, 1, axis=0), axis=1).min()) for c in found.values()]
    minimum_side = 35 if key == 'legacy' else 18
    if min(side_pixels) < minimum_side:
        raise VisionError('Penanda terlalu kecil pada foto. Dekatkan kamera atau naikkan resolusi.', detail)
    board = BOARDS[key]
    sx, sy = print_scale(settings, key)
    size = (round(board.size[0] * sx * PIXELS_PER_MM), round(board.size[1] * sy * PIXELS_PER_MM))
    matrix = model['matrix']
    x0, y0, x1, y1 = [round(v * s * PIXELS_PER_MM) for v, s in zip(board.roi, (sx, sy, sx, sy))]
    try:
        inverse = np.linalg.inv(matrix)
    except np.linalg.LinAlgError as exc:
        raise VisionError('Koreksi perspektif gagal. Ratakan alas dan ambil foto dari atas.', detail) from exc

    def visible(bounds):
        x0, y0, x1, y1 = bounds
        points = np.float32([[[x0, y0], [x1, y0], [x1, y1], [x0, y1]]])
        mapped = cv2.perspectiveTransform(points, inverse)[0]
        return bool(np.isfinite(mapped).all() and np.all(mapped >= 0)
                    and np.all(mapped < (image.shape[1], image.shape[0])))

    bounds = (x0, y0, x1, y1)
    if not visible(bounds):
        raise VisionError('Area kerja terpotong oleh foto. Semua area tengah alas harus terlihat.', detail)
    rectified = cv2.warpPerspective(image, matrix, size, flags=cv2.INTER_LINEAR, borderValue=(255, 255, 255))
    # Area putih di samping penanda dipakai untuk menyesuaikan warna.
    patch = (50, 12, 70, 25) if key == 'legacy' else (44, 11, 62, 24)
    wx0, wy0, wx1, wy1 = [round(v * s * PIXELS_PER_MM) for v, s in zip(patch, (sx, sy, sx, sy))]
    white_ref = np.median(rectified[wy0:wy1, wx0:wx1].reshape(-1, 3), axis=0)
    color_normalized = visible((wx0, wy0, wx1, wy1)) and bool(np.min(white_ref) > 90)
    if color_normalized:
        gains = 235 / np.maximum(white_ref, 1)
        rectified = np.clip(rectified.astype(np.float32) * gains, 0, 255).astype(np.uint8)
    gray = cv2.cvtColor(rectified[y0:y1, x0:x1], cv2.COLOR_BGR2GRAY)
    warnings = []
    if not calibrated:
        warnings.append('Distorsi lensa belum dikalibrasi.')
    if len(found) == 3:
        warnings.append('Satu penanda tidak terbaca. Empat penanda memberi pemeriksaan geometri lebih kuat.')
    if not color_normalized:
        warnings.append('Acuan kertas putih tidak valid. Pencocokan warna dapat terpengaruh.')
    quality = detail | {
        'geometry_valid': True, 'board_label': board.label, 'marker_nominal_mm': board.marker,
        'print_scale_xy': [sx, sy], 'roi_px': list(bounds), 'roi_mm': [v / PIXELS_PER_MM for v in bounds],
        'reprojection_rms_mm': round(model['rms'], 4),
        'reprojection_max_mm': round(model['max'], 4), 'homography_method': model['method'],
        'reprojection_rms_px_at_3ppm': round(model['rms'] * 3, 4),
        'min_marker_px': round(min(side_pixels), 1), 'lens_calibrated': calibrated,
        'laplacian_variance': round(float(cv2.Laplacian(gray, cv2.CV_64F).var()), 2),
        'pixels_per_mm': PIXELS_PER_MM, 'warnings': warnings, 'homography': matrix.tolist(),
        'white_reference_bgr': white_ref.tolist(), 'color_normalized': color_normalized,
    }
    return rectified, quality


def background_surface(lab):
    """Perkirakan warna alas dari median piksel di beberapa petak."""
    h, w = lab.shape[:2]
    h_small, w_small = max(h // 32, 6), max(w // 32, 6)
    reduced = cv2.resize(lab, (w_small * 8, h_small * 8), interpolation=cv2.INTER_AREA)
    tiles = reduced.reshape(h_small, 8, w_small, 8, 3).transpose(0, 2, 1, 3, 4)
    samples = np.median(tiles.reshape(h_small * w_small, 64, 3), axis=1)
    y, x = np.mgrid[-1:1:complex(h_small), -1:1:complex(w_small)]
    terms = np.column_stack([v.ravel() for v in (np.ones_like(x), x, y, x*x, y*y, x*y)])
    keep = np.ones(len(samples), dtype=bool)
    for _ in range(4):
        coeff = np.linalg.lstsq(terms[keep], samples[keep], rcond=None)[0]
        residual = np.linalg.norm(samples - terms @ coeff, axis=1)
        med = np.median(residual[keep])
        mad = np.median(np.abs(residual[keep] - med))
        candidate = residual <= med + max(4, 3 * mad)
        if candidate.sum() < len(samples) * .55 or np.array_equal(keep, candidate):
            break
        keep = candidate
    surface = (terms @ coeff).reshape(h_small, w_small, 3).astype(np.float32)
    return cv2.resize(surface, (w, h), interpolation=cv2.INTER_CUBIC)
