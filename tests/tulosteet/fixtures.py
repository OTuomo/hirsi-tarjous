# Synteettinen data tulosteiden testeihin (ei oikeaa asiakasdataa — repo on julkinen).
import json, copy
CUST = {'id': 'c1', 'name': 'TESTI ASIAKAS OY', 'address': 'Katu 1', 'city': 'Kalajoki', 'phone': '040-1112223',
        'billing_address': 'LASKUTIE 2', 'billing_postal_code': '85100', 'billing_city': 'KALAJOKI', 'email': 'testi@example.com'}
CUST2 = {'id': 'c2', 'name': 'Meikäläinen Matti', 'address': 'Kotipolku 3', 'city': 'Oulu', 'phone': None,
         'billing_address': None, 'billing_postal_code': None, 'billing_city': None, 'email': None}
def row(i, teksti, qty, unit, price, **kw):
    return {'id': i, 'productId': None, 'nimikeTeksti': teksti, 'desc': kw.pop('desc', ''), 'qty': qty, 'unit': unit, 'price': price,
            'basePrice': kw.pop('basePrice', price), 'priceManual': False, 'vatPercent': kw.pop('vatPercent', 25.5), 'hidden': kw.pop('hidden', False), **kw}
SECTIONS = [
    {'id': 1, 'name': 'Hirsikehikko', 'active': True, 'rows': [
        row(1, 'Höylähirsi 95x195', '415', 'jm', 18.5, desc='Höylähirsi 95x195 & ponttaus'),
        row(2, 'Kierretanko M12', 12, 'kpl', 4.46, basePrice=4.70),
        row(3, 'PIILOTETTU OVI', 1, 'kpl', 900, hidden=True),
        row(4, 'NOLLARIVI', 0, 'kpl', 50)]},
    {'id': 2, 'name': 'Ei käytössä -osio', 'active': False, 'rows': [row(5, 'PASSIIVINEN TUOTE', 3, 'kpl', 10)]},
    {'id': 3, 'name': 'Työ ja rahti', 'active': True, 'rows': [row(6, 'Rahti', 1, 'erä', 250, vatPercent=14), row(7, 'Ilman hintaa', 2, 'kpl', '')]}]
NOTE = 'SALAINEN-HUOMIO-XYZ laskutus vasta tammikuussa'
def quote(**kw):
    q = {'id': 'q1', 'created_at': '2026-12-01T10:00:00+00:00', 'customer_id': 'c1', 'quote_number': '2026-199', 'valid_until': '2026-12-15',
         'status': 'QUOTED', 'notes': 'Rantasauna 70x145 HH', 'total_net': 8000, 'total_vat': 2040, 'total_gross': 10040, 'is_template': False,
         'template_name': None, 'discount_amount': 0, 'footer_text': 'Tarjous EI sisällä seuraavia:\n- sähkötyöt & LVI\n- perustukset',
         'sections_json': json.dumps(SECTIONS), 'delivery_type': 'Hirsitoimitus', 'delivery_week': '2027-05', 'prod_tuotannossa': False,
         'prod_valmis': False, 'prod_toimitettu': False, 'packing_list_json': None, 'status_changed_at': '2026-12-02T10:00:00+00:00',
         'sale_type': 'tarjous', 'discount_percent': 0, 'requires_invoice': False, 'internal_note': NOTE, 'extra_discount_percent': 0,
         'extra_discount_display': 'hidden', 'deleted_at': None, 'source_template_name': None, 'print_template_name': False,
         'agreed_items': None, 'order_confirmed_on': None}
    q.update(copy.deepcopy(kw)); return q
PACK = [{'id': 1, 'name': 'Hirret', 'packageNumber': 1, 'rows': [
            {'nimikeTeksti': 'Höylähirsi 95x195', 'desc': '', 'qty': 415, 'unit': 'jm'}, {'isNote': True, 'nimikeTeksti': 'Suojaa sateelta'},
            {'nimikeTeksti': 'Pois jätetty', 'qty': 1, 'unit': 'kpl', 'excluded': True}]}]
MANY = [{'id': 1, 'name': 'Pitkä osio', 'active': True, 'rows': [row(i, f'Tuote {i}', i, 'kpl', 10 + i) for i in range(1, 71)]}]
