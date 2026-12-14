def count_vowels(text: str) -> int:
    vowels = "aeiouyаеёиоуыэюя"
    return sum(1 for char in text.lower() if char in vowels)


if __name__ == "__main__":
    sample_text = "Программирование на Python"
    res = count_vowels(sample_text)
    print(f"Vowels count: {res}")
