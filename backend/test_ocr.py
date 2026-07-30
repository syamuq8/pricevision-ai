import sys
import os

# Add backend directory to Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.services.ai_service import AIService, PRODUCT_CATALOG

def test_ocr_mapping():
    print("Testing upgraded score-based OCR matching logic...")
    
    # Test case 1: Samsung S24 Ultra packaging text containing common words
    print("\n--- Test Case 1: Samsung Galaxy S24 Ultra ---")
    mock_ocr_samsung = "Samsung Galaxy S24 Ultra 5G Mobile Phone Titanium Black 256GB"
    
    import app.services.ai_service as ai
    ai.HAS_EASYOCR = True
    
    class MockReader:
        def readtext(self, path):
            return [(None, mock_ocr_samsung)]
            
    ai.ocr_reader_instance = MockReader()
    
    result = AIService.analyze_image("dummy_path.jpg")
    print(f"OCR Text: '{result['ocr_text']}'")
    print(f"Matched Product: '{result['product_name']}' (ID: {result['product_id']})")
    assert result["product_id"] == "prod_samsung_s24", "Failed: Matched incorrect product!"
    print("SUCCESS: Samsung matched correctly!")
    
    # Test case 2: iPhone 15 Pro packaging text
    print("\n--- Test Case 2: Apple iPhone 15 Pro ---")
    mock_ocr_iphone = "Apple iPhone 15 Pro Natural Titanium A3102 128GB"
    
    class MockReaderIPhone:
        def readtext(self, path):
            return [(None, mock_ocr_iphone)]
            
    ai.ocr_reader_instance = MockReaderIPhone()
    
    result = AIService.analyze_image("dummy_path.jpg")
    print(f"OCR Text: '{result['ocr_text']}'")
    print(f"Matched Product: '{result['product_name']}' (ID: {result['product_id']})")
    assert result["product_id"] == "prod_iphone15", "Failed: Matched incorrect product!"
    print("SUCCESS: iPhone matched correctly!")
    
    # Test case 3: Sony WH-1000XM5 packaging text
    print("\n--- Test Case 3: Sony WH-1000XM5 ---")
    mock_ocr_sony = "Sony Wireless Noise Cancelling Headphones WH-1000XM5 Black"
    
    class MockReaderSony:
        def readtext(self, path):
            return [(None, mock_ocr_sony)]
            
    ai.ocr_reader_instance = MockReaderSony()
    
    result = AIService.analyze_image("dummy_path.jpg")
    print(f"OCR Text: '{result['ocr_text']}'")
    print(f"Matched Product: '{result['product_name']}' (ID: {result['product_id']})")
    assert result["product_id"] == "prod_sony_wh1000xm5", "Failed: Matched incorrect product!"
    print("SUCCESS: Sony matched correctly!")

if __name__ == "__main__":
    test_ocr_mapping()
