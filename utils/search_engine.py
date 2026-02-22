import re

class AdvancedSearchEngine:
    @staticmethod
    def normalize(text):
        """
        Normalizes text by converting to lowercase, removing special 
        characters (like commas, brackets), and trimming spaces[cite: 5, 6, 8].
        """
        if not text:
            return ""
        # Convert to lowercase [cite: 5]
        text = text.lower()
        # Remove special characters like (),,, etc. [cite: 6]
        text = re.sub(r'[(),]', ' ', text)
        # Collapse multiple spaces into one and trim leading/trailing spaces [cite: 8]
        text = re.sub(r'\s+', ' ', text).strip()
        return text

    @staticmethod
    def tokenize(text):
        """Splits the normalized query into individual word tokens[cite: 13, 55]."""
        normalized_text = AdvancedSearchEngine.normalize(text)
        return normalized_text.split() if normalized_text else []

    @staticmethod
    def is_match(query, item_name):
        """
        Checks if every token in the query exists in the normalized material name.
        Order does not matter[cite: 14, 16].
        """
        query_tokens = AdvancedSearchEngine.tokenize(query)
        normalized_item = AdvancedSearchEngine.normalize(item_name)
        
        for token in query_tokens:
            if token not in normalized_item:
                return False
        return True