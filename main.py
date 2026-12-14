def count_vowels(text: str) -> int:
    vowels = "aeiouyаеёиоуыэюя"
    return sum(1 for char in text.lower() if char in vowels)

def is_palindrome(text: str) -> bool:
    cleaned = "".join(char.lower() for char in text if char.isalnum())
    return cleaned == cleaned[::-1]

if __name__ == "__main__":
    sample_text = "Программирование на Python"
    res = count_vowels(sample_text)
    print(f"[INFO] Количество гласных в строке '{sample_text}': {res}")

    palindrome_sample = "А роза упала на лапу Азора"
    pal_res = is_palindrome(palindrome_sample)
    print(f"Is palindrome: {pal_res}")
