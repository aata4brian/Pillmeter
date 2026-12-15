"""Pembanding penentuan area obat dari tepi kertas dan potongan tengah."""

import cv2
import numpy as np

from app.boards import BOARDS
from app.vision import PIXELS_PER_MM

BOARD = BOARDS['a4_25']
SIZE = tuple(mm * PIXELS_PER_MM for mm in BOARD.size)
X0, Y0, X1, Y1 = (mm * PIXELS_PER_MM for mm in BOARD.roi)


def ordered_quad(vertices):
    middle = np.mean(vertices, axis=0)
    angles = np.arctan2(vertices[:, 1] - middle[1], vertices[:, 0] - middle[0])
    points = vertices[np.argsort(angles)]
    points = np.roll(points, -int(np.argmin(points.sum(axis=1))), axis=0)
    lengths = np.linalg.norm(points - np.roll(points, -1, axis=0), axis=1)
    if lengths[0] + lengths[2] > lengths[1] + lengths[3]:
        points = np.roll(points, -1, axis=0)
    return points


def paper_corners(image):
    """Cari bidang terang berbentuk segi empat dari citra keabuan."""
    scale = min(1, 780 / max(image.shape[:2]))
    grey = cv2.cvtColor(cv2.resize(image, None, fx=scale, fy=scale,
                                  interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
    grey = cv2.GaussianBlur(grey, (5, 5), 0)
    otsu, _ = cv2.threshold(grey, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)
    morph = cv2.getStructuringElement(cv2.MORPH_RECT, (9, 9))
    h, w = grey.shape
    for delta in (0, 8, 16, -8, -16):
        _, white = cv2.threshold(grey, float(np.clip(otsu + delta, 0, 255)), 255, cv2.THRESH_BINARY)
        white = cv2.morphologyEx(white, cv2.MORPH_CLOSE, morph)
        contours = cv2.findContours(white, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)[0]
        for contour in sorted(contours, key=cv2.contourArea, reverse=True):
            # Ambil kontur bidang terang. Lubang gelap dapat membentuk kontur tambahan.
            signed_area = cv2.contourArea(contour, oriented=True)
            if not .22 * h * w < -signed_area < .86 * h * w:
                continue
            hull = cv2.convexHull(contour)
            perimeter = cv2.arcLength(hull, True)
            for margin in (.012, .019, .028, .041):
                polygon = cv2.approxPolyDP(hull, perimeter * margin, True).reshape(-1, 2)
                if len(polygon) != 4 or not cv2.isContourConvex(polygon):
                    continue
                if np.any(polygon <= 2) or np.any(polygon >= np.array([w - 3, h - 3])):
                    continue
                points = ordered_quad(polygon)
                sides = np.linalg.norm(points - np.roll(points, -1, axis=0), axis=1)
                if not 1.16 <= (sides[1] + sides[3])/(sides[0] + sides[2]) <= 1.90:
                    continue
                if -signed_area / cv2.contourArea(points) < .83:
                    continue
                return (points.astype(np.float32) + .5) / scale - .5
    return None


def crop_paper(image):
    corners = paper_corners(image)
    if corners is None:
        return None
    target = np.float32([[0, 0], [SIZE[0]-1, 0], [SIZE[0]-1, SIZE[1]-1], [0, SIZE[1]-1]])
    transform = cv2.getPerspectiveTransform(corners, target)
    warped = cv2.warpPerspective(image, transform, SIZE, borderValue=(255, 255, 255))
    patch = warped[11*PIXELS_PER_MM:24*PIXELS_PER_MM, 44*PIXELS_PER_MM:62*PIXELS_PER_MM]
    return normalize(warped[Y0:Y1, X0:X1], patch)


def normalize(roi, patch):
    white = np.median(patch.reshape(-1, 3), axis=0)
    if np.min(white) <= 90:
        return roi
    return np.clip(roi.astype(np.float32) * (235 / white), 0, 255).astype(np.uint8)


def crop_fixed(image):
    if image.shape[1] > image.shape[0]:
        image = cv2.rotate(image, cv2.ROTATE_90_COUNTERCLOCKWISE)
    h, w = image.shape[:2]
    crop = image[round(.24*h):round(.76*h), round(.29*w):round(.71*w)]
    roi = cv2.resize(crop, (X1-X0, Y1-Y0), interpolation=cv2.INTER_LINEAR)
    rh, rw = roi.shape[:2]
    return normalize(roi, roi[round(.02*rh):round(.10*rh), round(.04*rw):round(.18*rw)])
