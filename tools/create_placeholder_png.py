"""
Create placeholder PNG files for SVG assets
These can be replaced with proper conversions later
"""
from PIL import Image, ImageDraw, ImageFont
import os

def create_placeholder(output_path, width, height, text):
    """Create a placeholder PNG with text"""
    # Create image with dark background
    img = Image.new('RGB', (width, height), color='#0F172A')
    draw = ImageDraw.Draw(img)
    
    # Add text
    try:
        font = ImageFont.truetype("arial.ttf", 48)
    except:
        font = ImageFont.load_default()
    
    # Draw text in center
    bbox = draw.textbbox((0, 0), text, font=font)
    text_width = bbox[2] - bbox[0]
    text_height = bbox[3] - bbox[1]
    
    x = (width - text_width) // 2
    y = (height - text_height) // 2
    
    draw.text((x, y), text, fill='#F8FAFC', font=font)
    
    # Draw border
    draw.rectangle([(0, 0), (width-1, height-1)], outline='#38BDF8', width=4)
    
    # Save
    img.save(output_path, 'PNG')
    print(f"Created placeholder: {output_path}")

if __name__ == "__main__":
    output_dir = "YYZA/game/images/cg"
    os.makedirs(output_dir, exist_ok=True)
    
    placeholders = [
        ("plan_1f.png", "主宅邸1F平面图\n(SVG Placeholder)"),
        ("plan_2f.png", "主宅邸2F平面图\n(SVG Placeholder)"),
        ("seat_d1_dinner.png", "d1晚餐坐席图\n(SVG Placeholder)")
    ]
    
    for filename, text in placeholders:
        output_path = os.path.join(output_dir, filename)
        create_placeholder(output_path, 1920, 1080, text)
    
    print("\nAll placeholders created!")
    print("\nNote: These are temporary placeholders.")
    print("Replace them with proper SVG conversions using external tools:")
    print("  - Open SVG in browser and export as PNG")
    print("  - Use Inkscape: inkscape --export-png=output.png input.svg")
    print("  - Use online converter: https://svgtopng.com/")
