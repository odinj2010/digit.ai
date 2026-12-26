from PIL import Image, ImageDraw
from pathlib import Path

FOLDER = Path(__file__).resolve().parent.parent / "assets/sprites"

def create_sprite(name, color, eye_type, mouth_type):
    # Create a 100x100 image with transparent background
    img = Image.new('RGBA', (100, 100), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    
    # Draw body (circle/blob)
    draw.ellipse([10, 10, 90, 90], fill=color, outline=(50, 100, 50, 255), width=3)
    
    # Draw Eyes
    if eye_type == "open":
        draw.ellipse([30, 35, 40, 45], fill=(0, 0, 0, 255))
        draw.ellipse([60, 35, 70, 45], fill=(0, 0, 0, 255))
    elif eye_type == "thinking":
        # One big, one small
        draw.ellipse([30, 32, 42, 44], fill=(0, 0, 0, 255)) # Left big
        draw.ellipse([62, 38, 68, 44], fill=(0, 0, 0, 255)) # Right small
    elif eye_type == "closed":
        # Lines
        draw.line([30, 40, 40, 40], fill=(0, 0, 0, 255), width=2)
        draw.line([60, 40, 70, 40], fill=(0, 0, 0, 255), width=2)
        
    # Draw Mouth
    if mouth_type == "smile":
        draw.arc([30, 50, 70, 80], 0, 180, fill=(0, 0, 0, 255), width=2)
    elif mouth_type == "open":
        draw.ellipse([40, 55, 60, 75], fill=(0, 0, 0, 255))
    elif mouth_type == "straight":
        draw.line([40, 65, 60, 65], fill=(0, 0, 0, 255), width=2)

    filename = FOLDER / f"{name}.png"
    img.save(filename)
    print(f"Created {filename}")

def generate_all():
    FOLDER.mkdir(parents=True, exist_ok=True)
        
    # 1. Idle: Green, Open Eyes, Smile
    create_sprite("idle", (100, 200, 100, 255), "open", "smile")
    
    # 2. Thinking: Blue-ish, Asym eyes, Straight mouth
    create_sprite("thinking", (100, 200, 200, 255), "thinking", "straight")
    
    # 3. Speaking: Green, Open Eyes, Open Mouth (O shape)
    create_sprite("speaking", (120, 220, 120, 255), "open", "open")
    
    # 4. Sleeping (optional/future): Darker green, Closed eyes
    create_sprite("sleeping", (80, 150, 80, 255), "closed", "smile")

if __name__ == "__main__":
    generate_all()