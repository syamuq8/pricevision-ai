import os
import sys
import unittest
import uuid

# Monkeypatch bcrypt for passlib compatibility on newer bcrypt versions
import bcrypt
if not hasattr(bcrypt, "__about__"):
    class About:
        __version__ = bcrypt.__version__
    bcrypt.__about__ = About

# Add app directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi.testclient import TestClient

from app import database
from app.services.ai_service import AIService
from app.services.provider_service import provider_registry
from app.utils.security import create_access_token, get_password_hash, verify_password
import main as server_main


class TestPriceVisionAIBackend(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        database.use_sqlite = True
        database.init_sqlite_db()
        self.test_email = f"test_{uuid.uuid4().hex[:6]}@gmail.com"
        self.test_password = "password123"

    def test_security_helpers(self):
        """Test hashing and JWT tokens"""
        hashed = get_password_hash(self.test_password)
        self.assertTrue(verify_password(self.test_password, hashed))
        self.assertFalse(verify_password("wrongpassword", hashed))
        token = create_access_token("user_123")
        self.assertIsNotNone(token)

    def test_ai_vision_analysis_and_overrides(self):
        """Test AI vision image search mapping, real ONNX image scan, and user overrides"""
        details = AIService.analyze_image("test_iphone.jpg")
        self.assertEqual(details["brand"], "Apple")
        self.assertEqual(details["product_id"], "prod_iphone15")
        self.assertTrue(0.0 <= details["confidence_score"] <= 1.0)

        details_rand = AIService.analyze_image("random_gadget.png")
        self.assertIn("product_name", details_rand)
        self.assertIn("confidence_score", details_rand)

        # User override must never be clobbered by image color/vision
        override = AIService.analyze_image("random_gadget.png", override_query="Sony PlayStation 5")
        self.assertIn("PlayStation 5", override["product_name"])
        self.assertEqual(override["brand"], "Sony")

        # Real Nothing Phone PNG in uploads/ (must NOT mismatch to MacBook Air M3)
        nothing_img = os.path.join(os.path.dirname(os.path.dirname(__file__)), "uploads", "5f07879a-1448-4d91-88c0-35a0013e617d.png")
        if os.path.exists(nothing_img):
            nothing_res = AIService.analyze_image(nothing_img, original_filename="IMG_20261221.png")
            self.assertNotEqual(nothing_res["product_id"], "prod_macbook_m3")
            self.assertIn("Smartphones", nothing_res["category"])

    def test_ai_semantic_and_unmatched_ml(self):
        """Test semantic catalog matches AND unmatched product ML classification/pricing"""
        matches = AIService.semantic_search("headphones")
        self.assertTrue(len(matches) > 0)
        self.assertEqual(matches[0]["brand"], "Sony")

        # Unmatched products must NOT falsely hijack onto wrong catalog entries
        watch_profile = AIService.build_product_profile("Apple Watch Ultra 2")
        self.assertFalse(watch_profile["is_catalog_match"])
        self.assertEqual(watch_profile["product_name"], "Apple Watch Ultra 2")
        self.assertIn("Wearables", watch_profile["category"])
        self.assertGreater(watch_profile["base_price"], 15000)

        tv_profile = AIService.build_product_profile("Samsung 55 inch 4K OLED Smart TV")
        self.assertFalse(tv_profile["is_catalog_match"])
        self.assertEqual(tv_profile["brand"], "Samsung")
        self.assertIn("TV", tv_profile["category"])
        self.assertGreater(tv_profile["base_price"], 20000)

        s23_profile = AIService.build_product_profile("Samsung Galaxy S23 5G")
        self.assertFalse(s23_profile["is_catalog_match"])
        self.assertNotEqual(s23_profile["product_id"], "prod_samsung_s24")

        iphone13_profile = AIService.build_product_profile("Apple iPhone 13 128GB")
        self.assertFalse(iphone13_profile["is_catalog_match"])
        self.assertNotEqual(iphone13_profile["product_id"], "prod_iphone15")
        self.assertIn("Smartphones", iphone13_profile["category"])

        # Similar products should return valid image URLs and relevant category items
        similar = AIService.recommend_similar_products("prod_dynamic_xyz", category_hint="Footwear")
        self.assertTrue(len(similar) > 0)
        self.assertEqual(similar[0]["category"], "Footwear")
        self.assertIn("images.unsplash.com/photo-", similar[0]["image_url"])

    def test_url_extraction_and_endpoints(self):
        """Test URL parsing returns product_name and API endpoints execute cleanly"""
        client = TestClient(server_main.app)

        health = client.get("/api/health")
        self.assertEqual(health.status_code, 200)

        url_res = client.post(
            "/api/products/search/url",
            json={"url": "https://www.amazon.in/Apple-Watch-Series-9-Smartwatch/dp/B0CH123456"},
        )
        self.assertEqual(url_res.status_code, 200)
        payload = url_res.json()
        self.assertIn("product_name", payload["product_details"])
        self.assertIn("Watch", payload["product_details"]["product_name"])
        self.assertNotEqual(payload["product_details"]["product_id"], "prod_iphone15")
        self.assertTrue(len(payload["results"]) > 0)

        text_res = client.post(
            "/api/products/search/text",
            json={"query": "Nothing Phone 3 5G"},
        )
        self.assertEqual(text_res.status_code, 200)
        t_payload = text_res.json()
        self.assertEqual(t_payload["product_details"]["brand"], "Nothing")
        self.assertIn("Smartphones", t_payload["product_details"]["category"])
        self.assertTrue(len(t_payload["results"]) > 0)

        # Category + platform filtering: Mobile Accessories + exact selected platforms
        opts_res = client.get("/api/products/options")
        self.assertEqual(opts_res.status_code, 200)
        opts_data = opts_res.json()
        cat_ids = {c["id"] for c in opts_data["categories"]}
        self.assertIn("Electronics - Mobile Accessories", cat_ids)

        acc_res = client.post(
            "/api/products/search/text",
            json={
                "query": "Spigen MagSafe Back Cover for iPhone 15",
                "category": "Electronics - Mobile Accessories",
                "platforms": ["Amazon", "Flipkart", "Croma"],
            },
        )
        self.assertEqual(acc_res.status_code, 200)
        acc_payload = acc_res.json()
        self.assertEqual(acc_payload["product_details"]["category"], "Electronics - Mobile Accessories")
        returned_sites = {r["site_name"] for r in acc_payload["results"]}
        self.assertEqual(returned_sites, {"Amazon", "Flipkart", "Croma"})
        self.assertEqual(acc_payload["additional_stores"], [])

    async def test_provider_registry(self):
        """Test concurrent mock provider searching and price differences"""
        results = await provider_registry.search_all("Apple iPhone 15 Pro", "Electronics - Smartphones", 120000.0)
        self.assertTrue(len(results) > 0)
        self.assertTrue(results[0]["price"] <= results[-1]["price"])
        for r in results:
            self.assertIn("site_name", r)
            self.assertIn("price", r)
            self.assertIn("discount", r)
            self.assertIn("rating", r)
            self.assertNotIn(" ", r["url"])

    async def test_database_crud(self):
        """Test user database registration, profile, wishlist, alerts, history"""
        hashed_pwd = get_password_hash(self.test_password)
        user_dict = {
            "email": self.test_email,
            "full_name": "Test User",
            "hashed_password": hashed_pwd,
            "is_admin": False,
        }
        user = await database.create_user(user_dict)
        self.assertEqual(user["email"], self.test_email)

        fetched = await database.get_user_by_email(self.test_email)
        self.assertIsNotNone(fetched)
        self.assertEqual(fetched["full_name"], "Test User")

        prod = {
            "product_id": "prod_iphone15",
            "title": "iPhone 15 Pro",
            "price": 125000,
            "url": "https://amazon.in/dp/mock",
            "site_name": "Amazon",
        }
        wish = await database.add_to_wishlist(user["id"], prod)
        self.assertEqual(wish["product_id"], "prod_iphone15")

        wishlist_items = await database.get_wishlist(user["id"])
        self.assertEqual(len(wishlist_items), 1)
        self.assertEqual(wishlist_items[0]["title"], "iPhone 15 Pro")

        removed = await database.remove_from_wishlist(user["id"], wish["id"])
        self.assertTrue(removed)

    def test_direct_signup_duplicate_email_phone_and_account_hub(self):
        """Test direct signup, duplicate email/phone rejection, login, visited list, and orders."""
        from fastapi.testclient import TestClient
        from app.main import app
        client = TestClient(app)

        reg_email = f"direct_user_{id(self)}@example.com"
        reg_phone = "+917013639099"

        reg_res = client.post(
            "/api/auth/register",
            json={
                "email": reg_email,
                "password": self.test_password,
                "full_name": "Priya Sharma",
                "phone_number": reg_phone,
            },
        )
        self.assertEqual(reg_res.status_code, 200)
        v_user = reg_res.json()
        self.assertEqual(v_user["phone_number"], reg_phone)
        self.assertIn("account_sync_token", v_user)
        self.assertTrue(v_user["account_sync_token"])

        # Duplicate Email ID must fail and not create a second account
        dup_email_res = client.post(
            "/api/auth/register",
            json={
                "email": reg_email.upper(),
                "password": self.test_password,
                "full_name": "Another Person",
                "phone_number": "9988776655",
            },
        )
        self.assertEqual(dup_email_res.status_code, 400)
        self.assertIn("already have an account", dup_email_res.json()["detail"].lower())

        # Duplicate Phone Number in alternate formatting must fail and not create a second account
        for alt_phone in ("7013639099", "+91 7013639099"):
            dup_phone_res = client.post(
                "/api/auth/register",
                json={
                    "email": f"other_{alt_phone.replace(' ', '')}_{id(self)}@example.com",
                    "password": self.test_password,
                    "full_name": "Second Person",
                    "phone_number": alt_phone,
                },
            )
            self.assertEqual(dup_phone_res.status_code, 400)
            self.assertIn("already have an account", dup_phone_res.json()["detail"].lower())

        # Login with email ID & password
        login_res = client.post(
            "/api/auth/login",
            json={
                "email": reg_email,
                "password": self.test_password,
                "account_sync_token": v_user["account_sync_token"],
            },
        )
        self.assertEqual(login_res.status_code, 200)
        jwt_tok = login_res.json()["access_token"]
        hdrs = {"Authorization": f"Bearer {jwt_tok}"}

        # Log visited item & order, then verify dashboard returns visited, history, orders
        v_res = client.post(
            "/api/account/visited",
            headers=hdrs,
            json={
                "product_id": "prod_sony_wh1000xm5",
                "title": "Sony WH-1000XM5 Headphones",
                "site_name": "Tata Cliq",
                "url": "https://www.tatacliq.com/sony-wh1000xm5/p-mp123",
                "price": 23599,
                "category": "Electronics - Audio",
            },
        )
        self.assertEqual(v_res.status_code, 200)

        o_res = client.post(
            "/api/account/orders",
            headers=hdrs,
            json={
                "product_id": "prod_sony_wh1000xm5",
                "title": "Sony WH-1000XM5 Headphones",
                "site_name": "Tata Cliq",
                "price": 23599,
                "url": "https://www.tatacliq.com/sony-wh1000xm5/p-mp123",
            },
        )
        self.assertEqual(o_res.status_code, 200)

        dash_res = client.get("/api/account/dashboard", headers=hdrs)
        self.assertEqual(dash_res.status_code, 200)
        dash = dash_res.json()
        self.assertEqual(dash["user"]["phone_number"], reg_phone)
        self.assertEqual(len(dash["visited"]), 1)
        self.assertEqual(len(dash["orders"]), 1)
        self.assertIn("history", dash)


if __name__ == "__main__":
    unittest.main()
