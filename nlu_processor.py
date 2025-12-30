# nlu_processor.py
import json
import re

class ThirukkuralNLU:
    def __init__(self, data_path):
        with open(data_path, 'r', encoding='utf-8') as f:
            self.thirukkural_data = json.load(f)
        self.kural_map = {item['kural_number']: item for item in self.thirukkural_data}

    def process_query(self, query_text):
        query_text_lower = query_text.lower()

        # 1. Direct Kural Number Query
        kural_num_match = re.search(r'(குறள்|kural)\s*(\d+)', query_text_lower)
        if kural_num_match:
            kural_number = int(kural_num_match.group(2))
            return self._get_kural_info(kural_number)

        # 2. Query for Kural by content/theme (simplified)
        if "நட்பு" in query_text_lower or "friendship" in query_text_lower:
            # In a real system, you'd have thematic mappings in your data
            # For demo, let's pick a famous one about friendship
            return self._get_kural_info(781) # கள்ளி படர்கொள் காடேபோலாம்
        elif "அன்பு" in query_text_lower or "love" in query_text_lower:
            return self._get_kural_info(73) # அன்பின் வழியது உயிர்நிலை
        elif "கடவுள்" in query_text_lower or "god" in query_text_lower:
            return self._get_kural_info(1)

        # 3. Greetings
        if "வணக்கம்" in query_text_lower or "hi" in query_text_lower or "hello" in query_text_lower:
            return {"type": "greeting", "response_tamil": "வணக்கம்! திருக்குறள் பற்றி என்ன தெரிந்து கொள்ள விரும்புகிறீர்கள்?", "response_english": "Hello! What would you like to know about Thirukkural?"}

        # 4. General help
        if "உதவி" in query_text_lower or "help" in query_text_lower:
            return {"type": "help", "response_tamil": "திருக்குறள் எண் அல்லது திருக்குறளின் தலைப்பு பற்றி கேட்கலாம். உதாரணம்: 'குறள் 10-ன் பொருள் என்ன?' அல்லது 'நட்பு பற்றி திருக்குறள் என்ன சொல்கிறது?'", "response_english": "You can ask for a Kural by number or by theme. For example: 'What is the meaning of Kural 10?' or 'What does Thirukkural say about friendship?'"}


        return {"type": "unknown", "response_tamil": "மன்னிக்கவும், எனக்குப் புரியவில்லை. வேறு விதமாகக் கேட்க முடியுமா?", "response_english": "Sorry, I didn't understand. Can you rephrase that?"}

    def _get_kural_info(self, kural_number):
        kural = self.kural_map.get(kural_number)
        if kural:
            response_tamil = (
                f"குறள் {kural['kural_number']}: {kural['tamil_text']}\n"
                f"பொருள் (மு.வரதராசனார்): {kural['tamil_explanation_varadarajan']}"
            )
            response_english = (
                f"Kural {kural['kural_number']}: {kural['english_translation_pope']}\n"
                f"Meaning: {kural['english_meaning_simplified']}"
            )
            return {
                "type": "kural_info",
                "kural_data": kural,
                "response_tamil": response_tamil,
                "response_english": response_english
            }
        else:
            return {"type": "not_found", "response_tamil": f"குறள் எண் {kural_number} கிடைக்கவில்லை.", "response_english": f"Kural number {kural_number} not found."}