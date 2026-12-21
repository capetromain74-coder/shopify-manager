"""Tests hors ligne : aucun appel a Shopify, GOAT ou Anthropic."""
import json
import os
import unittest
from unittest import mock

os.environ.setdefault('SHOPIFY_ACCESS_TOKEN', 'test')

from services import color_manager, goat_client, seo_engine as seo


def product(title, sku=''):
    return {'title': title, 'variants': [{'sku': sku}]}


class MetaTitle(unittest.TestCase):
    def test_complet(self):
        self.assertEqual(seo.generate_meta_title(product('Nike Mind 002 Light Smoke Grey', 'HQ4308-003')),
                         'Nike Mind 002 Light Smoke Grey (HQ4308-003) | KP SHOES')

    def test_sans_sku_ni_variante(self):
        self.assertEqual(seo.generate_meta_title({'title': 'Nike Dunk Low', 'variants': []}), 'Nike Dunk Low | KP SHOES')

    def test_longueur(self):
        for n in range(5, 200, 5):
            t = seo.generate_meta_title(product(('Nike Dunk ' * 30)[:n].strip(), 'AB1234-001'))
            self.assertTrue(0 < len(t) <= seo.META_TITLE_MAX, t)

    def test_collectible_sans_reference_interne(self):
        self.assertNotIn('2026_3', seo.generate_meta_title(product('Coffret Pokemon Dracaufeu', '2026_3')))


class Coloris(unittest.TestCase):
    def test_modeles(self):
        for title, expected in {
            'UGG Lowmel Lo Chestnut': 'Chestnut',
            'UGG Tazz II Slipper Rocky Oak': 'Rocky Oak',
            'ASICS Gel-1130 White Rusted Rock': 'White Rusted Rock',
            'Nike Kobe 1 Protro City of Champions': 'City of Champions',
            'Air Jordan 4 Retro Cacao Wow': 'Cacao Wow',
            'New Balance 990v6 Grey': 'Grey',
            'Autry Medalist Low White Black': 'White Black',
            'On Running Cloud 6 Waterproof All Black': 'All Black',
        }.items():
            self.assertEqual(seo.extract_colorway(title), expected, title)

    def test_silhouette(self):
        self.assertEqual(seo._clean_silhouette('Gell 1130'), 'Gel-1130')
        self.assertEqual(seo._clean_silhouette('Gel Kayano 14'), 'Gel-Kayano 14')
        self.assertEqual(seo._clean_silhouette('Air Force 1'), 'Air Force 1')


class ReferenceExacte(unittest.TestCase):
    def search(self, sku, hits, **kw):
        raw = json.dumps({'results': [{'hits': hits}]})
        with mock.patch.object(goat_client, '_goat_post', return_value=raw):
            return goat_client.search(sku, **kw)

    def test_mauvais_produit_refuse(self):
        self.assertIsNone(self.search('2026_3', [{'sku': 'XX 1', 'name': 'Autre', 'slug': 'autre'}]))

    def test_tiret_ou_espace(self):
        r = self.search('DD1391-100', [{'sku': 'ZZ 9', 'slug': 'a'}, {'sku': 'DD1391 100', 'slug': 'b'}])
        self.assertEqual(r['slug'], 'b')

    def test_double_reference(self):
        self.assertEqual(self.search('0660461/0660463', [{'sku': '0660463', 'slug': 'b'}])['slug'], 'b')

    def test_recherche_par_nom(self):
        self.assertEqual(self.search('Nike Dunk', [{'sku': 'ZZ 9', 'slug': 'a'}], exact=False)['slug'], 'a')


class Categorie(unittest.TestCase):
    def test_categorie_posee_sans_couleur(self):
        calls = []

        def gql(query, variables=None):
            calls.append((query, variables))
            if 'productUpdate' in query:
                return {'data': {'productUpdate': {'userErrors': []}}}
            return {'data': {'product': {'title': 'Nike Kobe 1 Protro City of Champions', 'category': None,
                                         'variants': {'edges': []}, 'color': None}}}
        with mock.patch.object(color_manager, 'shopify_graphql', side_effect=gql):
            r = color_manager.apply_color(1)
        self.assertEqual(r['status'], 'skipped')
        self.assertEqual(r['category_set'], 'Baskets')
        self.assertTrue(any('productUpdate' in q for q, _ in calls))


if __name__ == '__main__':
    unittest.main()
