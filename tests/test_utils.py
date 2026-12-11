"""
Tests for geojson generation
"""

import random
import unittest

import geojson
from geojson.utils import (
    generate_random,
    map_coords,
    map_geometries,
    map_tuples,
)


def generate_bbox():
    min_lat = random.random() * 180.0 - 90.0
    max_lat = random.random() * 180.0 - 90.0
    if min_lat > max_lat:
        min_lat, max_lat = max_lat, min_lat
    min_lon = random.random() * 360.0 - 180.0
    max_lon = random.random() * 360.0 - 180.0
    if min_lon > max_lon:
        min_lon, max_lon = max_lon, min_lon
    return [min_lon, min_lat, max_lon, max_lat]


def check_polygon_bbox(polygon, bbox):
    min_lon, min_lat, max_lon, max_lat = bbox
    eps = 1e-3
    for linear_ring in polygon['coordinates']:
        for coordinate in linear_ring:
            if not (min_lon-eps <= coordinate[0] <= max_lon+eps
                    and min_lat-eps <= coordinate[1] <= max_lat+eps):
                return False
    return True


def check_point_bbox(point, bbox):
    min_lon, min_lat, max_lon, max_lat = bbox
    eps = 1e-3
    if (
        min_lon - eps <= point["coordinates"][0] <= max_lon + eps
        and min_lat - eps <= point["coordinates"][1] <= max_lat + eps
    ):
        return True
    return False


class TestGenerateRandom(unittest.TestCase):
    def test_simple_polygon(self):
        for _ in range(5000):
            bbox = [-180.0, -90.0, 180.0, 90.0]
            result = generate_random('Polygon')
            self.assertIsInstance(result, geojson.geometry.Polygon)
            self.assertTrue(geojson.geometry.check_polygon(result))
            self.assertTrue(check_polygon_bbox(result, bbox))

    def test_bbox_polygon(self):
        for _ in range(5000):
            bbox = generate_bbox()
            result = generate_random('Polygon', boundingBox=bbox)
            self.assertIsInstance(result, geojson.geometry.Polygon)
            self.assertTrue(geojson.geometry.check_polygon(result))
            self.assertTrue(check_polygon_bbox(result, bbox))

    def test_bbox_point(self):
        for _ in range(5000):
            bbox = generate_bbox()
            result = generate_random("Point", boundingBox=bbox)
            self.assertIsInstance(result, geojson.geometry.Point)
            self.assertTrue(geojson.geometry.check_point(result))
            self.assertTrue(check_point_bbox(result, bbox))

    def test_raise_value_error(self):
        with self.assertRaises(ValueError):
            generate_random("MultiPolygon")


class TestMapGeometries(unittest.TestCase):
    def test_with_simple_type(self):
        new_point = map_geometries(
            lambda g: geojson.MultiPoint([g["coordinates"]]),
            geojson.Point((-115.81, 37.24)),
        )
        self.assertEqual(new_point, geojson.MultiPoint([(-115.81, 37.24)]))

    def test_with_feature_collection(self):
        new_point = map_geometries(
            lambda g: geojson.MultiPoint([g["coordinates"]]),
            geojson.FeatureCollection([geojson.Point((-115.81, 37.24))]),
        )
        self.assertEqual(
            new_point,
            geojson.FeatureCollection(
                [geojson.MultiPoint([geojson.Point((-115.81, 37.24))])]
            ),
        )

    def test_raise_value_error(self):
        invalid_object = geojson.Feature(type="InvalidType")
        with self.assertRaises(ValueError):
            map_geometries(lambda g: g, invalid_object)

    def test_feature_does_not_mutate_input(self):
        point = geojson.Point((-115.81, 37.24))
        feature = geojson.Feature(
            id="1",
            geometry=point,
            properties={"name": "orig"},
            bbox=[-115.81, 37.24, -115.81, 37.24],
        )
        for original in (feature, dict(feature)):
            with self.subTest(obj_type=type(original)):
                mapped = map_geometries(
                    lambda g: geojson.Point((1.0, 2.0)), original
                )
                self.assertIsNot(mapped, original)
                self.assertIs(original["geometry"], point)
                self.assertIsInstance(mapped, type(original))
                self.assertEqual(mapped["geometry"], geojson.Point((1.0, 2.0)))
                self.assertEqual(mapped["id"], "1")
                self.assertEqual(mapped["properties"], {"name": "orig"})
                self.assertEqual(
                    mapped["bbox"], [-115.81, 37.24, -115.81, 37.24]
                )

    def test_feature_null_geometry_does_not_mutate_input(self):
        feature = geojson.Feature(id="empty", geometry=None, properties={"a": 1})
        mapped = map_geometries(lambda g: g, feature)
        self.assertIsNot(mapped, feature)
        self.assertIsNone(mapped["geometry"])
        self.assertEqual(mapped["id"], "empty")
        self.assertEqual(mapped["properties"], {"a": 1})

    def test_preserves_extra_members_on_collections(self):
        gc = geojson.GeometryCollection(
            [geojson.Point((1, 2))],
            bbox=[1, 2, 1, 2],
            meta="gc",
        )
        mapped_gc = map_geometries(lambda g: geojson.Point((3, 4)), gc)
        self.assertEqual(mapped_gc["bbox"], [1, 2, 1, 2])
        self.assertEqual(mapped_gc["meta"], "gc")
        self.assertEqual(gc["geometries"][0], geojson.Point((1, 2)))

        feat = geojson.Feature(
            geometry=geojson.Point((1, 2)),
            properties={"name": "f1"},
        )
        fc = geojson.FeatureCollection(
            [feat],
            bbox=[1, 2, 1, 2],
            meta="fc",
        )
        mapped_fc = map_geometries(lambda g: geojson.Point((3, 4)), fc)
        self.assertEqual(mapped_fc["bbox"], [1, 2, 1, 2])
        self.assertEqual(mapped_fc["meta"], "fc")
        self.assertIsNot(mapped_fc["features"][0], feat)
        self.assertEqual(fc["features"][0]["geometry"], geojson.Point((1, 2)))
        self.assertEqual(
            mapped_fc["features"][0]["geometry"], geojson.Point((3, 4))
        )

    def test_map_coords_preserves_extra_data_and_original(self):
        fc = geojson.FeatureCollection([
            {
                "type": "Feature",
                "properties": {"label": "f"},
                "geometry": {
                    "type": "Point",
                    "coordinates": [-142.505993, 27.779555],
                    "properties": {"dogs": 5, "cats": 6, "frogs": 7},
                },
            }
        ])
        mapped = map_coords(lambda x: x / 2, fc)

        # Mapped output preserves extra/foreign members on geometry and feature
        self.assertEqual(
            mapped["features"][0]["geometry"]["coordinates"],
            (-71.2529965, 13.8897775),
        )
        self.assertEqual(
            mapped["features"][0]["geometry"]["properties"],
            {"dogs": 5, "cats": 6, "frogs": 7},
        )
        self.assertEqual(mapped["features"][0]["properties"], {"label": "f"})

        # Original FeatureCollection and nested Feature/geometry are untouched
        self.assertIsNot(mapped["features"][0], fc["features"][0])
        self.assertEqual(
            fc["features"][0]["geometry"]["coordinates"],
            [-142.505993, 27.779555],
        )
        self.assertEqual(
            fc["features"][0]["geometry"]["properties"],
            {"dogs": 5, "cats": 6, "frogs": 7},
        )

    def test_map_tuples_preserves_extra_members_on_geometry(self):
        point = {
            "type": "Point",
            "coordinates": [10.0, 20.0],
            "bbox": [10.0, 20.0, 10.0, 20.0],
            "custom": "value",
        }
        mapped = map_tuples(lambda c: (c[1], c[0]), point)
        self.assertEqual(mapped["coordinates"], (20.0, 10.0))
        self.assertEqual(mapped["bbox"], [10.0, 20.0, 10.0, 20.0])
        self.assertEqual(mapped["custom"], "value")
        self.assertEqual(point["coordinates"], [10.0, 20.0])
