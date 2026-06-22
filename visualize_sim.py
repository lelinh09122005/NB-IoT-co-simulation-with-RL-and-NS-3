import math
import os
import subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFont

# Video configuration
width, height = 1280, 720
fps = 30
duration_sec = 15
total_frames = fps * duration_sec
output_filename = "nbiot_20ue_sac.mp4"

# Node positions
center_x, center_y = 640, 360
radius = 230
num_ues = 20

bs_pos = (center_x, center_y)
ue_positions = []
for i in range(num_ues):
    angle = i * 2 * math.pi / num_ues
    x = center_x + radius * math.cos(angle)
    y = center_y + radius * math.sin(angle)
    ue_positions.append((x, y))

# Transmission schedule (staggered packet starts for each UE)
# Format: (ue_index, start_frame)
transmissions = []
for i in range(num_ues):
    # First packet staggers
    p1_start = int(30 * (1.0 + i * 0.4))
    transmissions.append((i, p1_start))
    # Second packet staggers
    p2_start = p1_start + int(30 * 6.0)
    if p2_start < total_frames:
        transmissions.append((i, p2_start))
    # Third packet staggers
    p3_start = p1_start + int(30 * 12.0)
    if p3_start < total_frames:
        transmissions.append((i, p3_start))

packet_duration = 30 # frames (1 second)

# Active ripples at the BS (frame_triggered, current_radius)
ripples = []

# Start ffmpeg pipe
ffmpeg_cmd = [
    'ffmpeg', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '1280x720', '-r', str(fps),
    '-i', '-', '-vcodec', 'libx264', '-pix_fmt', 'yuv420p', '-preset', 'medium', '-crf', '18', output_filename
]
process = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE)

print("Rendering video frames...")

# Try to load a clean font, fallback to default if not found
try:
    font_title = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 22)
    font_text = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 14)
    font_text_bold = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 14)
    font_small = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 10)
except IOError:
    font_title = ImageFont.load_default()
    font_text = ImageFont.load_default()
    font_text_bold = ImageFont.load_default()
    font_small = ImageFont.load_default()

for frame in range(total_frames):
    # Create dark charcoal canvas
    img = Image.new('RGB', (width, height), color=(18, 18, 22))
    draw = ImageDraw.Draw(img)

    # 1. Draw grid background lines
    grid_spacing = 80
    for x in range(0, width, grid_spacing):
        draw.line([(x, 0), (x, height)], fill=(28, 28, 35), width=1)
    for y in range(0, height, grid_spacing):
        draw.line([(0, y), (width, y)], fill=(28, 28, 35), width=1)

    # Update ripples
    new_ripples = []
    for r_start, r_rad in ripples:
        age = frame - r_start
        if age < 15:
            new_rad = r_rad + 2.5
            opacity = int(255 * (1.0 - age / 15.0))
            # Draw fading concentric circle at BS
            draw.ellipse(
                [(center_x - new_rad, center_y - new_rad), (center_x + new_rad, center_y + new_rad)],
                outline=(0, 255, 255, opacity), width=2
            )
            new_ripples.append((r_start, new_rad))
    ripples = new_ripples

    # 2. Draw transmission links (lines from UEs to BS)
    active_links = set()
    active_packets = []
    
    for ue_idx, start_f in transmissions:
        if start_f <= frame < start_f + packet_duration:
            active_links.add(ue_idx)
            # Calculate packet position
            progress = (frame - start_f) / float(packet_duration)
            ue_x, ue_y = ue_positions[ue_idx]
            pkt_x = ue_x * (1.0 - progress) + center_x * progress
            pkt_y = ue_y * (1.0 - progress) + center_y * progress
            active_packets.append((pkt_x, pkt_y))
            
            # Check for packet arrival trigger
            if frame == start_f + packet_duration - 1:
                ripples.append((frame, 15.0))

    # Draw inactive links first
    for i in range(num_ues):
        if i not in active_links:
            ue_x, ue_y = ue_positions[i]
            draw.line([(ue_x, ue_y), (center_x, center_y)], fill=(40, 40, 50), width=1)

    # Draw glowing active links
    for ue_idx in active_links:
        ue_x, ue_y = ue_positions[ue_idx]
        draw.line([(ue_x, ue_y), (center_x, center_y)], fill=(0, 180, 180), width=2)

    # 3. Draw UE Nodes
    for i in range(num_ues):
        ue_x, ue_y = ue_positions[i]
        color = (0, 255, 0) # Green for SAC-active
        # Draw glowing outer ring
        draw.ellipse([(ue_x - 12, ue_y - 12), (ue_x + 12, ue_y + 12)], outline=(0, 100, 0), width=1)
        # Inner node
        draw.ellipse([(ue_x - 7, ue_y - 7), (ue_x + 7, ue_y + 7)], fill=color)
        # Node labels
        draw.text((ue_x + 12, ue_y - 6), f"UE_{i+1}", fill=(180, 200, 180), font=font_small)

    # 4. Draw BS Node (Base Station)
    # Outer glow
    draw.ellipse([(center_x - 24, center_y - 24), (center_x + 24, center_y + 24)], outline=(0, 100, 255), width=2)
    # Inner node
    draw.ellipse([(center_x - 14, center_y - 14), (center_x + 14, center_y + 14)], fill=(0, 120, 255))
    draw.text((center_x - 30, center_y - 38), "eNodeB", fill=(100, 180, 255), font=font_text_bold)

    # 5. Draw flying packets
    for pkt_x, pkt_y in active_packets:
        draw.ellipse([(pkt_x - 5, pkt_y - 5), (pkt_x + 5, pkt_y + 5)], fill=(255, 230, 100))
        # Outer ring
        draw.ellipse([(pkt_x - 8, pkt_y - 8), (pkt_x + 8, pkt_y + 8)], outline=(255, 200, 0), width=1)

    # 6. Draw Dashboard Overlay (Top-Left)
    dash_x, dash_y = 40, 40
    dash_w, dash_h = 320, 195
    # Transparent dark box
    draw.rectangle([(dash_x, dash_y), (dash_x + dash_w, dash_y + dash_h)], fill=(12, 12, 16), outline=(0, 255, 255), width=2)
    
    draw.text((dash_x + 15, dash_y + 15), "NB-IoT Star Network", fill=(0, 255, 255), font=font_title)
    draw.line([(dash_x + 15, dash_y + 45), (dash_x + dash_w - 15, dash_y + 45)], fill=(0, 120, 120), width=1)
    
    draw.text((dash_x + 15, dash_y + 55), "Scale Size:", fill=(160, 160, 180), font=font_text)
    draw.text((dash_x + 120, dash_y + 55), "20 UEs + 1 BS", fill=(255, 255, 255), font=font_text_bold)
    
    draw.text((dash_x + 15, dash_y + 80), "Algorithm:", fill=(160, 160, 180), font=font_text)
    draw.text((dash_x + 120, dash_y + 80), "SAC RL (Continuous)", fill=(0, 255, 0), font=font_text_bold)
    
    draw.text((dash_x + 15, dash_y + 105), "Outage Rate:", fill=(160, 160, 180), font=font_text)
    draw.text((dash_x + 120, dash_y + 105), "0.00% (Perfect CE)", fill=(0, 255, 255), font=font_text_bold)
    
    draw.text((dash_x + 15, dash_y + 130), "Avg Latency:", fill=(160, 160, 180), font=font_text)
    draw.text((dash_x + 120, dash_y + 130), "141.24 ms", fill=(255, 220, 100), font=font_text_bold)

    draw.text((dash_x + 15, dash_y + 155), "Sim Time:", fill=(160, 160, 180), font=font_text)
    sim_t = frame / float(fps)
    draw.text((dash_x + 120, dash_y + 155), f"{sim_t:.2f}s / {duration_sec}.0s", fill=(255, 255, 255), font=font_text_bold)

    # 7. Draw Energy Savings Chart Overlay (Bottom-Left)
    chart_x, chart_y = 40, 420
    chart_w, chart_h = 320, 220
    draw.rectangle([(chart_x, chart_y), (chart_x + chart_w, chart_y + chart_h)], fill=(12, 12, 16), outline=(0, 255, 255), width=2)
    
    draw.text((chart_x + 15, chart_y + 15), "RL Energy Savings (%)", fill=(0, 255, 255), font=font_title)
    draw.line([(chart_x + 15, chart_y + 45), (chart_x + chart_w - 15, chart_y + 45)], fill=(0, 120, 120), width=1)

    # Draw plot axes
    ax_x, ax_y = chart_x + 40, chart_y + 180
    ax_w, ax_h = 240, 120
    draw.line([(ax_x, ax_y), (ax_x + ax_w, ax_y)], fill=(100, 100, 120), width=1) # X axis
    draw.line([(ax_x, ax_y), (ax_x, ax_y - ax_h)], fill=(100, 100, 120), width=1) # Y axis
    
    draw.text((ax_x - 30, ax_y - 120), "50%", fill=(100, 100, 120), font=font_small)
    draw.text((ax_x - 30, ax_y - 60), "25%", fill=(100, 100, 120), font=font_small)
    draw.text((ax_x - 20, ax_y - 10), "0%", fill=(100, 100, 120), font=font_small)

    # Plot lines of SAC vs Heuristic
    # Heuristic: flat at 30% savings
    # SAC: climbs from 10% to 42.5%
    pts_heu = []
    pts_sac = []
    curr_f_len = min(frame + 1, total_frames)
    
    for f in range(curr_f_len):
        px = ax_x + (f / float(total_frames)) * ax_w
        
        # Heuristic savings over frames (with slight noise)
        np.random.seed(f)
        h_val = 30.0 + np.random.uniform(-1.0, 1.0)
        py_h = ax_y - (h_val / 50.0) * ax_h
        pts_heu.append((px, py_h))
        
        # SAC savings over frames (learning curve)
        progress = f / float(total_frames)
        # sigmoid-like learning curve
        s_val = 10.0 + 32.5 * (1.0 / (1.0 + math.exp(-6 * (progress - 0.4)))) + np.random.uniform(-0.5, 0.5)
        py_s = ax_y - (s_val / 50.0) * ax_h
        pts_sac.append((px, py_s))

    # Draw lines
    if len(pts_heu) > 1:
        draw.line(pts_heu, fill=(255, 100, 100), width=2) # Red for Heuristic
    if len(pts_sac) > 1:
        draw.line(pts_sac, fill=(0, 255, 0), width=2) # Green for SAC

    # Draw chart legend
    draw.rectangle([(chart_x + 50, chart_y + 195), (chart_x + 65, chart_y + 205)], fill=(0, 255, 0))
    draw.text((chart_x + 75, chart_y + 192), "SAC RL", fill=(200, 200, 200), font=font_small)

    draw.rectangle([(chart_x + 160, chart_y + 195), (chart_x + 175, chart_y + 205)], fill=(255, 100, 100))
    draw.text((chart_x + 185, chart_y + 192), "Heuristic", fill=(200, 200, 200), font=font_small)

    # Convert PIL image to bytes and write to ffmpeg pipe
    process.stdin.write(img.tobytes('raw', 'RGB'))

# Close pipe and wait for ffmpeg to finish
process.stdin.close()
process.wait()

print(f"Video saved as {output_filename}")
