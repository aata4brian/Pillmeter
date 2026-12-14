"""Hitung tablet dan kapsul dari warna dan bentuknya."""
from dataclasses import dataclass

import cv2
import numpy as np
from scipy import ndimage as ndi
from skimage.feature import peak_local_max
from skimage.morphology import h_maxima
from skimage.segmentation import watershed

from .vision import background_surface

CLASSES = 'ABCD'
ORANGE_REFERENCE_RADIUS = 18
TABLET_B_MIN_CHROMA = 15.25
TABLET_B_MIN_LAB_B = 141
TABLET_B_RECOVERY_CHROMA = 18.0
TABLET_B_MIN_RECOVERY_RADIUS = 17.0
TABLET_B_MIN_SEPARATION = 26
# Arah warna dan luas acuan diperoleh dari foto yang berisi satu jenis obat.
ANGLES = np.deg2rad([-22., 147., 57., 162.])
DIRECTIONS = np.stack((np.cos(ANGLES), np.sin(ANGLES)), axis=1).astype(np.float32)
CAPSULE_AREA = {'A': 2350, 'D': 1640}
D_GAP_MIN_AREA = .06 * CAPSULE_AREA['D']
PINK_CHROMA_OFFSET = 44
PINK_TIP_AREA = 870
PINK_MIN_AREA = 370
KERNEL = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
CONNECTIVITY = np.ones((3, 3), dtype=np.uint8)
TABLET_CLOSE = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))
PALETTE = {'A': (141, 33, 176), 'B': (34, 109, 26),
           'C': (18, 94, 204), 'D': (147, 107, 14)}


@dataclass
class Region:
    label: str
    count: int
    contour: np.ndarray
    center: tuple[int, int]
    review: bool


def color_fields(roi):
    small = cv2.resize(roi, None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA)
    lab = cv2.cvtColor(cv2.GaussianBlur(small, (3, 3), 0), cv2.COLOR_BGR2LAB)
    delta = lab.astype(np.float32) - background_surface(lab.astype(np.float32))
    chroma = delta[:, :, 1:]
    closest = np.argmax(chroma @ DIRECTIONS.T, axis=2)
    strength = np.linalg.norm(chroma, axis=2)
    usable = (strength >= 11) & ((delta[:, :, 0] < -13) | (strength >= 20))
    usable[:4] = usable[-4:] = False
    usable[:, :4] = usable[:, -4:] = False
    masks = {label: usable & (closest == i) for i, label in enumerate(CLASSES)}
    return small, lab, masks, chroma


def capsule_gaps(cleaned, filled):
    """Keluarkan celah latar yang luasnya minimal 6% dari satu kapsul hijau."""
    holes, _ = ndi.label(filled & (cleaned == 0))
    excluded = np.bincount(holes.ravel()) >= D_GAP_MIN_AREA
    excluded[0] = False
    return excluded[holes]


def capsule_regions(mask, label):
    cleaned = cv2.morphologyEx(mask.astype(np.uint8), cv2.MORPH_OPEN, KERNEL)
    cleaned = cv2.morphologyEx(cleaned, cv2.MORPH_CLOSE, KERNEL, iterations=2)
    filled = ndi.binary_fill_holes(cleaned)
    components, _ = ndi.label(filled, structure=CONNECTIVITY)
    gaps = capsule_gaps(cleaned, filled) if label == 'D' else None
    nominal = CAPSULE_AREA[label]
    for number, bounds in enumerate(ndi.find_objects(components), 1):
        part = (components[bounds] == number).astype(np.uint8)
        gap_area = 0 if gaps is None else np.count_nonzero(gaps[bounds] & (part != 0))
        relative_area = (int(part.sum()) - gap_area) / nominal
        if relative_area < .42:
            continue
        contour = max(cv2.findContours(part, cv2.RETR_EXTERNAL,
                                       cv2.CHAIN_APPROX_SIMPLE)[0], key=cv2.contourArea)
        _, dimensions, _ = cv2.minAreaRect(contour)
        long, short = sorted(dimensions, reverse=True)
        if short < 8:
            continue
        count = max(1, round(relative_area))
        review = (count > 1 or gap_area > 0 or abs(relative_area - count) > .25
                  or not 1.32 <= long / short <= 3.5)
        offset = np.array([[[bounds[1].start, bounds[0].start]]], dtype=np.int32)
        global_contour = contour + offset
        moments = cv2.moments(global_contour)
        center = (round(moments['m10'] / moments['m00']),
                  round(moments['m01'] / moments['m00']))
        yield Region(label, count, global_contour, center, review)


def split_pink_tip(part, estimated_units):
    """Pisahkan ujung kapsul yang menempel jika pusatnya stabil pada dua ambang."""
    if estimated_units < 2:
        return None
    padded = np.pad(part, 1)
    distances = cv2.distanceTransform(padded, cv2.DIST_L2, 5)
    distances = cv2.GaussianBlur(distances, (0, 0), 1.7)
    interior = distances > 7
    _, sensitive_count = ndi.label(h_maxima(distances, 1.1) & interior)
    markers, clear_count = ndi.label(h_maxima(distances, 2.0) & interior)
    if clear_count < 2 or sensitive_count != clear_count:
        return None
    if clear_count not in (estimated_units - 1, estimated_units):
        return None
    segments = watershed(-distances, markers, mask=padded)[1:-1, 1:-1]
    sizes = np.bincount(segments.ravel())[1:]
    if not np.all((sizes >= .33 * PINK_TIP_AREA) & (sizes <= 1.72 * PINK_TIP_AREA)):
        return None
    return segments


def pink_region(part, offset, count, review):
    contours, _ = cv2.findContours(part, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    contour = max(contours, key=cv2.contourArea) + offset
    moments = cv2.moments(contour)
    if not moments['m00']:
        return None
    center = (round(moments['m10'] / moments['m00']), round(moments['m01'] / moments['m00']))
    return Region('A', count, contour, center, review)


def pink_capsule_regions(lab, mask):
    """Hitung kapsul merah muda dari ujung yang masih terlihat saat saling menempel."""
    silhouette = list(capsule_regions(mask, 'A'))
    red_green = lab[:, :, 1]
    pink = mask & (red_green >= np.median(red_green) + PINK_CHROMA_OFFSET)
    closed = cv2.morphologyEx(pink.astype(np.uint8), cv2.MORPH_CLOSE, KERNEL, iterations=2)
    components, _ = ndi.label(ndi.binary_fill_holes(closed), structure=CONNECTIVITY)
    tips = []
    for number, bounds in enumerate(ndi.find_objects(components), 1):
        part = (components[bounds] == number).astype(np.uint8)
        area = int(part.sum())
        if area < PINK_MIN_AREA:
            continue
        offset = np.array([[[bounds[1].start, bounds[0].start]]], dtype=np.int32)
        units = max(1, round(area / PINK_TIP_AREA))
        labels = split_pink_tip(part, units)
        if labels is not None:
            separated = [pink_region((labels == i).astype(np.uint8), offset, 1, True)
                         for i in range(1, int(labels.max()) + 1)]
            if all(region is not None for region in separated):
                tips.extend(separated)
                continue
        combined = pink_region(part, offset, units, units > 1)
        if combined is not None:
            tips.append(combined)
    if not tips:
        return silhouette

    for region in silhouette:
        inside = [tip for tip in tips
                  if cv2.pointPolygonTest(region.contour, tip.center, False) >= 0]
        if region.review or sum(tip.count for tip in inside) != region.count:
            for tip in inside:
                tip.review = True
    if sum(tip.count for tip in tips) != sum(region.count for region in silhouette):
        for tip in tips:
            tip.review = True
    return tips


def tablet_regions(lab, mask, label, *, axis=None):
    if mask.sum() < 240:
        return
    if axis is None:
        axis = 1 if label == 'B' else 0
    channel = cv2.GaussianBlur(lab[:, :, axis], (5, 5), 1)
    circles = cv2.HoughCircles(channel, cv2.HOUGH_GRADIENT, 1, 25,
                               param1=35, param2=12,
                               minRadius=13 if label == 'B' else 12, maxRadius=23)
    if circles is None:
        return
    for cx, cy, r in np.rint(circles[0]).astype(int):
        inner = max(4, round(.69 * r))
        if (cx-inner < 0 or cy-inner < 0 or cx+inner >= mask.shape[1]
                or cy+inner >= mask.shape[0]):
            continue
        coords = np.arange(-inner, inner+1)
        disk = coords[:, None] ** 2 + coords[None, :] ** 2 <= inner ** 2
        support = float(mask[cy-inner:cy+inner+1, cx-inner:cx+inner+1][disk].mean())
        if support < .53:
            continue
        contour = cv2.ellipse2Poly((cx, cy), (r, r), 0, 0, 360, 12).reshape(-1, 1, 2)
        yield Region(label, 1, contour, (int(cx), int(cy)), support < .73)


def orange_regions(lab, mask):
    """Cari tablet jingga yang terlewat karena tepi lingkarannya putus."""
    circles = list(tablet_regions(lab, mask, 'C'))
    yield from circles
    if not mask.any():
        return

    remaining = mask.astype(np.uint8)
    nominal_area = np.pi * ORANGE_REFERENCE_RADIUS ** 2
    for part in circles:
        radius = int(np.ptp(part.contour[:, 0, 0])) // 2
        cv2.circle(remaining, part.center, round(1.1 * radius), 0, -1)
    remaining = cv2.morphologyEx(remaining, cv2.MORPH_OPEN, KERNEL)
    _, labels, stats, centers = cv2.connectedComponentsWithStats(remaining)
    for number, (x, y, width, height, area) in enumerate(stats[1:], 1):
        if not .44 * nominal_area <= area <= 1.28 * nominal_area:
            continue
        cx, cy = np.rint(centers[number]).astype(int)
        if any(np.hypot(cx - part.center[0], cy - part.center[1]) < 1.55 * ORANGE_REFERENCE_RADIUS
               for part in circles):
            continue
        patch = (labels[y:y+height, x:x+width] == number).astype(np.uint8)
        distance = cv2.distanceTransform(np.pad(patch, 1), cv2.DIST_L2, 5)
        if distance.max() < .40 * ORANGE_REFERENCE_RADIUS:
            continue
        contours, _ = cv2.findContours(patch, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        contour = max(contours, key=cv2.contourArea)
        hull_area = cv2.contourArea(cv2.convexHull(contour))
        if not hull_area or cv2.contourArea(contour) / hull_area < .72:
            continue
        contour += np.array([[[x, y]]], dtype=np.int32)
        yield Region('C', 1, contour, (int(cx), int(cy)), True)


def circle_core(image, center, radius):
    """Ambil piksel di bagian tengah lingkaran agar tepi tidak ikut terbaca."""
    x, y = center
    inner = max(4, round(.69 * radius))
    axis = np.arange(-inner, inner + 1)
    disk = axis[:, None] ** 2 + axis[None, :] ** 2 <= inner ** 2
    return image[y-inner:y+inner+1, x-inner:x+inner+1][disk]


def recovered_green_tablets(tablet_mask, yellow_delta, centers):
    """Cari tablet hijau dari pusat daerah bulat dan warna di bagian tengah."""
    if np.count_nonzero(tablet_mask) < 700:
        return
    closed = cv2.morphologyEx(tablet_mask.astype(np.uint8), cv2.MORPH_CLOSE, TABLET_CLOSE)
    filled = ndi.binary_fill_holes(closed).astype(np.uint8)
    distances = cv2.distanceTransform(filled, cv2.DIST_L2, 5)
    smoothed = cv2.GaussianBlur(distances, (0, 0), 1.25)
    peaks = peak_local_max(smoothed, min_distance=15, threshold_abs=14.5, exclude_border=14)
    for y, x in peaks:
        if distances[y, x] < TABLET_B_MIN_RECOVERY_RADIUS:
            continue
        if any(np.hypot(x - px, y - py) < TABLET_B_MIN_SEPARATION for px, py in centers):
            continue
        center = (int(x), int(y))
        radius = int(np.clip(round(smoothed[y, x]), 16, 23))
        inner = round(.69 * radius)
        h, w = tablet_mask.shape
        if x-inner < 0 or y-inner < 0 or x+inner >= w or y+inner >= h:
            continue
        if circle_core(tablet_mask, center, radius).mean() < .82:
            continue
        if np.median(circle_core(yellow_delta, center, radius)) < TABLET_B_RECOVERY_CHROMA:
            continue
        centers.append(center)
        contour = cv2.ellipse2Poly(center, (radius, radius), 0, 0, 360, 12).reshape(-1, 1, 2)
        yield Region('B', 1, contour, center, True), radius


def check_green_residue(part, remaining, tablet_mask, lab):
    """Periksa lagi komponen kecil yang warnanya lebih mirip tablet hijau."""
    if part.count != 1:
        return part
    area = cv2.contourArea(part.contour)
    if not 850 <= area <= 2420:
        return part
    x, y, width, height = cv2.boundingRect(part.contour)
    bounds = np.s_[y:y+height, x:x+width]
    silhouette = np.zeros((height, width), dtype=np.uint8)
    translated = part.contour - np.array([[[x, y]]], dtype=np.int32)
    cv2.drawContours(silhouette, [translated], -1, 1, cv2.FILLED)
    foreground = (silhouette != 0) & (remaining[bounds] != 0)
    if not foreground.any():
        return part
    if tablet_mask[bounds][foreground].mean() < .78 or np.median(lab[bounds][:, :, 2][foreground]) < 145:
        return part
    units = round(area / 1100)
    return Region('B', units, part.contour, part.center, True)


def green_regions(lab, tablet_mask, capsule_mask, yellow_delta):
    """Hitung tablet hijau dulu, baru perkirakan kapsul dari area sisanya."""
    green = tablet_mask | capsule_mask
    remaining = green.astype(np.uint8)
    centers = []
    # Ujung kapsul bisa terbaca sebagai lingkaran kecil pada tahap Hough.
    angle = np.linspace(0, 2 * np.pi, 36, endpoint=False)
    for part in tablet_regions(lab, green, 'B'):
        x, y = part.center
        radius = int(np.ptp(part.contour[:, 0, 0])) // 2
        if radius < 16:
            continue
        b_coverage = float(circle_core(tablet_mask, part.center, radius).mean())
        if b_coverage < .73:
            continue
        yi = (y + np.rint((radius + 6) * np.sin(angle)).astype(int)).clip(0, green.shape[0] - 1)
        xi = (x + np.rint((radius + 6) * np.cos(angle)).astype(int)).clip(0, green.shape[1] - 1)
        # Banyak piksel hijau di luar lingkaran bisa berarti ini ujung kapsul.
        if b_coverage < .90 and green[yi, xi].mean() > .40:
            continue
        centers.append(part.center)
        corrected = np.median(circle_core(yellow_delta, part.center, radius))
        absolute = np.median(circle_core(lab[:, :, 2], part.center, radius))
        if corrected < TABLET_B_MIN_CHROMA and absolute < TABLET_B_MIN_LAB_B:
            continue
        part.review = part.review or b_coverage < .90
        cv2.circle(remaining, part.center, radius + 1, 0, -1)
        yield part
    for part, radius in recovered_green_tablets(tablet_mask, yellow_delta, centers):
        cv2.circle(remaining, part.center, radius + 1, 0, -1)
        yield part
    if np.count_nonzero(remaining & tablet_mask) >= 440:
        for part in tablet_regions(lab, remaining, 'B', axis=2):
            x, y = part.center
            radius = int(np.ptp(part.contour[:, 0, 0])) // 2
            if radius < 16 or any(np.hypot(x - px, y - py) < TABLET_B_MIN_SEPARATION for px, py in centers):
                continue
            if circle_core(remaining & tablet_mask, part.center, radius).mean() < .86:
                continue
            if np.median(circle_core(yellow_delta, part.center, radius)) < TABLET_B_RECOVERY_CHROMA:
                continue
            part.review = True
            centers.append(part.center)
            cv2.circle(remaining, part.center, radius + 1, 0, -1)
            yield part
    for part in capsule_regions(remaining, 'D'):
        yield check_green_residue(part, remaining, tablet_mask, lab)


def count_photo(roi):
    """Hitung objek yang terlihat dan tandai area yang perlu dicek ulang."""
    small, lab, masks, chroma = color_fields(roi)
    regions = pink_capsule_regions(lab, masks['A'])
    regions.extend(orange_regions(lab, masks['C']))
    regions.extend(green_regions(lab, masks['B'], masks['D'], chroma[:, :, 1]))
    return small, regions, np.logical_or.reduce(list(masks.values())).astype(np.uint8) * 255


def summarize(regions):
    return {label: sum(part.count for part in regions if part.label == label) for label in CLASSES}


def annotate(roi, regions):
    rotate = roi.shape[0] > roi.shape[1]
    image = cv2.rotate(roi, cv2.ROTATE_90_CLOCKWISE) if rotate else roi.copy()
    for part in regions:
        color = PALETTE[part.label]
        contour = part.contour.copy()
        x, y = part.center
        if rotate:
            contour[:, 0] = np.column_stack((roi.shape[0] - 1 - part.contour[:, 0, 1],
                                             part.contour[:, 0, 0]))
            x, y = roi.shape[0] - 1 - y, x
        cv2.polylines(image, [contour], True, color, 2, cv2.LINE_AA)
        label = part.label + (f' x{part.count}' if part.count > 1 else '')
        if part.review:
            label += '*'
        (width, height), tail = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, .49, 1)
        x = min(max(1, x-width//2), image.shape[1]-width-5)
        y = min(max(height+6, y), image.shape[0]-tail-2)
        cv2.rectangle(image, (x-2, y-height-3), (x+width+3, y+tail), color, -1)
        cv2.putText(image, label, (x, y), cv2.FONT_HERSHEY_SIMPLEX, .49, (255, 255, 255), 1, cv2.LINE_AA)
    return image
