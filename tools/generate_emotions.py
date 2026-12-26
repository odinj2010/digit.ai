from PIL import Image, ImageDraw
from pathlib import Path

FOLDER = Path(__file__).resolve().parent.parent / "assets/sprites"

def create_sprite(name, color, eye_type, mouth_type):
    img = Image.new('RGBA', (100, 100), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    
    # Body
    draw.ellipse([10, 10, 90, 90], fill=color, outline=(50, 50, 50, 255), width=3)
    
    # Eyes
    if eye_type == "open":
        draw.ellipse([30, 35, 40, 45], fill=(0, 0, 0, 255))
        draw.ellipse([60, 35, 70, 45], fill=(0, 0, 0, 255))
    elif eye_type == "sad":
        # Looking down/half closed
        draw.arc([30, 35, 40, 45], 180, 360, fill=(0, 0, 0, 255), width=2)
        draw.arc([60, 35, 70, 45], 180, 360, fill=(0, 0, 0, 255), width=2)
    elif eye_type == "excited":
        # Big wide eyes
        draw.ellipse([28, 33, 42, 47], fill=(255, 255, 255, 255), outline=(0,0,0,255))
        draw.ellipse([58, 33, 72, 47], fill=(255, 255, 255, 255), outline=(0,0,0,255))
        draw.ellipse([32, 37, 38, 43], fill=(0, 0, 0, 255))
        draw.ellipse([62, 37, 68, 43], fill=(0, 0, 0, 255))
        
    # Mouth
    if mouth_type == "smile":
        draw.arc([30, 50, 70, 80], 0, 180, fill=(0, 0, 0, 255), width=2)
    elif mouth_type == "frown":
        draw.arc([30, 60, 70, 90], 180, 360, fill=(0, 0, 0, 255), width=2)
    elif mouth_type == "big_smile":
        draw.chord([30, 50, 70, 80], 0, 180, fill=(0, 0, 0, 255))

    filename = FOLDER / f"{name}.png"
    img.save(filename)
    print(f"Created {filename}")

if __name__ == "__main__":
    FOLDER.mkdir(parents=True, exist_ok=True)
    # Sad: Blueish
    create_sprite("sad", (100, 150, 200, 255), "sad", "frown")
    # Excited: Bright Yellow-Green
    create_sprite("excited", (150, 230, 100, 255), "excited", "big_smile")
