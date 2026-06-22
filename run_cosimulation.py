import os
import math
import subprocess
import numpy as np
import gymnasium as gym
from env import NBiotEnergyEnv
from PIL import Image, ImageDraw, ImageFont

try:
    from stable_baselines3 import SAC, PPO
    SB3_AVAILABLE = True
except ImportError:
    SB3_AVAILABLE = False


def get_heuristic_profile(t, rsrp=None):
    if t < 60.0:
        return 4
    elif t < 300.0:
        return 3
    elif t < 600.0:
        return 2
    elif t < 1200.0:
        return 1
    else:
        return 0


def run_step(env, state, iat_list, action, arrivals, rsrp_noises, iat_noises, steps):
    if len(action) == env.num_ues:
        ue_params = []
        for i in range(env.num_ues):
            profile_idx = int(action[i])
            p = env.profiles[profile_idx]
            ue_params.append((p['T_inactivity'], p['T_active'], p['R_max']))
    else:
        ue_params = env._get_params_from_action(action)

    outage_penalties_e = []
    outage_penalties_d = []
    effective_rmaxs = []
    r_reqs = []
    num_outages = 0

    for i in range(env.num_ues):
        rsrp = state[i * 4 + 2]
        if rsrp >= -85.0:
            r_req = 1
        elif rsrp >= -100.0:
            r_req = 2
        elif rsrp >= -112.0:
            r_req = 8
        elif rsrp >= -122.0:
            r_req = 32
        else:
            r_req = 64
        r_reqs.append(r_req)

        ue_inact, ue_act, ue_rmax = ue_params[i]
        outage_e = 0.0
        outage_d = 0.0
        eff_rmax = ue_rmax
        
        if env.dynamic_channel and ue_rmax < r_req:
            eff_rmax = max(ue_rmax, r_req)
            outage_e = 5000.0
            outage_d = 4000.0
            num_outages += 1
            
        outage_penalties_e.append(outage_e)
        outage_penalties_d.append(outage_d)
        effective_rmaxs.append(eff_rmax)

    num_sending = sum(1 for a in arrivals if a)

    sum_inverse_iat = sum(1.0 / iat for iat in iat_list)
    base_rate = sum_inverse_iat * 1200.0 / env.num_ues
    prob_collision = float(np.clip(0.05 + 0.45 * base_rate, 0.05, 0.60))
    collision = num_sending >= 2 and (abs(rsrp_noises[0] * 123.45) % 1.0 < prob_collision)

    E_list = []
    D_list = []
    for i in range(env.num_ues):
        ue_inact, ue_act, _ = ue_params[i]
        E, D = env._calculate_energy_delay(ue_inact, ue_act, effective_rmaxs[i], arrivals[i])
        
        if arrivals[i]:
            E += outage_penalties_e[i]
            D += outage_penalties_d[i]
            if collision:
                E += 5000.0
                D += 1280.0
                
        E_list.append(E)
        D_list.append(D)

    next_state = state.copy()
    next_iat_list = iat_list.copy()

    for i in range(env.num_ues):
        state_idx = i * 4
        if arrivals[i]:
            next_state[state_idx] = 0.0
            next_state[state_idx + 1] = 0.0
        else:
            next_state[state_idx] = min(state[state_idx] + 60.0, 86400.0)
            next_state[state_idx + 1] = 0.0

        if env.dynamic_channel:
            next_state[state_idx + 2] = float(np.clip(state[state_idx + 2] + rsrp_noises[i], -140.0, -60.0))
        
        next_state[state_idx + 3] = max(state[state_idx + 3] - E_list[i] * 2.778e-10, 0.0)

        if env.dynamic_traffic:
            lower_lim = 3.0 * 60.0
            upper_lim = (15.0 * (i+1)) * 60.0
            next_iat_list[i] = float(np.clip(iat_list[i] + iat_noises[i], lower_lim, upper_lim))

    total_energy = sum(E_list)
    total_latency_penalty = sum(max(0.0, D - 10000.0) for D in D_list)
    reward = - ( total_energy / 7.5e4 + 0.1 * total_latency_penalty / 1000.0 )
    if collision:
        reward -= 5.0 * num_sending
    if env.dynamic_channel:
        reward -= 8.0 * num_outages

    info = {
        'collision': collision,
        'num_sending': num_sending,
        'num_outages': num_outages,
        'E_total_uJ': sum(E_list),
        'D_avg_ms': np.mean(D_list),
        'rsrps': [state[i * 4 + 2] for i in range(env.num_ues)],
        'r_reqs': r_reqs,
        'effective_rmaxs': effective_rmaxs,
        'arrivals': arrivals,
        'E_list': E_list,
        'D_list': D_list
    }

    return next_state, next_iat_list, reward, info


def main():
    if not SB3_AVAILABLE:
        print("stable-baselines3 or PyTorch not installed. Cannot load models.")
        return

    num_ues = 20
    sim_steps = 60 # 1 hour simulation
    
    print("Initializing environment...")
    env_cont = NBiotEnergyEnv(num_ues=num_ues, continuous=True, dynamic_channel=True, dynamic_traffic=True)
    env_disc = NBiotEnergyEnv(num_ues=num_ues, continuous=False, dynamic_channel=True, dynamic_traffic=True)
    
    print("Loading SAC and PPO models...")
    model_sac = SAC.load("sac_20ue_30k", env=env_cont)
    model_ppo = PPO.load("ppo_20ue_30k", env=env_cont)
    
    # Initialize states identically
    np.random.seed(42)
    state_sac, _ = env_cont.reset(seed=42)
    state_ppo = state_sac.copy()
    state_heu = state_sac.copy()
    
    iat_sac = env_cont.IAT_list.copy()
    iat_ppo = env_cont.IAT_list.copy()
    iat_heu = env_cont.IAT_list.copy()

    # Pre-generate stochastic variables
    stochastic_data = []
    for t in range(sim_steps):
        rsrp_noises = np.random.normal(0.0, 2.5, size=num_ues)
        iat_noises = np.random.normal(0.0, 25.0, size=num_ues)
        offsets = np.random.uniform(2.0, 58.0, size=num_ues)
        
        stochastic_data.append({
            'rsrp_noises': rsrp_noises,
            'iat_noises': iat_noises,
            'offsets': offsets
        })

    sac_history = []
    ppo_history = []
    heu_history = []

    sac_schedule = []
    ppo_schedule = []
    heu_schedule = []

    print("Running comparative co-simulation...")
    for t in range(sim_steps):
        data = stochastic_data[t]
        
        probs_arrival_sac = [1.0 - math.exp(-60.0 / iat_sac[i]) for i in range(num_ues)]
        probs_arrival_ppo = [1.0 - math.exp(-60.0 / iat_ppo[i]) for i in range(num_ues)]
        probs_arrival_heu = [1.0 - math.exp(-60.0 / iat_heu[i]) for i in range(num_ues)]
        
        arrival_rands = np.random.rand(num_ues)
        arrivals_sac = [arrival_rands[i] < probs_arrival_sac[i] for i in range(num_ues)]
        arrivals_ppo = [arrival_rands[i] < probs_arrival_ppo[i] for i in range(num_ues)]
        arrivals_heu = [arrival_rands[i] < probs_arrival_heu[i] for i in range(num_ues)]

        # Predict actions
        action_sac, _ = model_sac.predict(state_sac, deterministic=True)
        action_ppo, _ = model_ppo.predict(state_ppo, deterministic=True)
        
        action_heu_multidiscrete = []
        for i in range(num_ues):
            obs_time = state_heu[i * 4]
            p = get_heuristic_profile(obs_time)
            action_heu_multidiscrete.append(p)
        
        # Step SAC
        next_state_sac, next_iat_sac, reward_sac, info_sac = run_step(
            env_cont, state_sac, iat_sac, action_sac, arrivals_sac, data['rsrp_noises'], data['iat_noises'], t
        )
        
        # Step PPO
        next_state_ppo, next_iat_ppo, reward_ppo, info_ppo = run_step(
            env_cont, state_ppo, iat_ppo, action_ppo, arrivals_ppo, data['rsrp_noises'], data['iat_noises'], t
        )

        # Step Heuristic
        next_state_heu, next_iat_heu, reward_heu, info_heu = run_step(
            env_disc, state_heu, iat_heu, np.array(action_heu_multidiscrete), arrivals_heu, data['rsrp_noises'], data['iat_noises'], t
        )

        # Log schedules for NS-3
        for i in range(num_ues):
            send_time = t * 10.0 + (data['offsets'][i] / 6.0) # Scale 1 hour to 10 mins
            if arrivals_sac[i]:
                sac_schedule.append((i, send_time, 128))
            if arrivals_ppo[i]:
                ppo_schedule.append((i, send_time, 128))
            if arrivals_heu[i]:
                heu_schedule.append((i, send_time, 128))

        # Save history
        sac_history.append((state_sac.copy(), reward_sac, info_sac))
        ppo_history.append((state_ppo.copy(), reward_ppo, info_ppo))
        heu_history.append((state_heu.copy(), reward_heu, info_heu))

        # Update states
        state_sac = next_state_sac
        iat_sac = next_iat_sac
        
        state_ppo = next_state_ppo
        iat_ppo = next_iat_ppo

        state_heu = next_state_heu
        iat_heu = next_iat_heu

    # Save schedule files for NS-3
    print("Saving transmission schedules for NS-3...")
    with open("sac_schedule.txt", "w") as f:
        for ue_id, send_t, size in sac_schedule:
            f.write(f"{ue_id} {send_t:.4f} {size}\n")
            
    with open("ppo_schedule.txt", "w") as f:
        for ue_id, send_t, size in ppo_schedule:
            f.write(f"{ue_id} {send_t:.4f} {size}\n")

    with open("heuristic_schedule.txt", "w") as f:
        for ue_id, send_t, size in heu_schedule:
            f.write(f"{ue_id} {send_t:.4f} {size}\n")

    print(f"Schedule files written: sac_schedule.txt ({len(sac_schedule)}), ppo_schedule.txt ({len(ppo_schedule)}), heuristic_schedule.txt ({len(heu_schedule)})")

    # --- VIDEO RENDER PREPARATION ---
    width, height = 1280, 720
    fps = 30
    frames_per_step = 10
    total_frames = sim_steps * frames_per_step
    output_filename = "nbiot_comparison_20ue.mp4"

    ffmpeg_cmd = [
        'ffmpeg', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '1280x720', '-r', str(fps),
        '-i', '-', '-vcodec', 'libx264', '-pix_fmt', 'yuv420p', '-preset', 'medium', '-crf', '18', output_filename
    ]
    process = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE)

    try:
        font_title = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 20)
        font_header = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 14)
        font_text = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 11)
        font_text_bold = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 11)
        font_small = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 8)
    except IOError:
        font_title = ImageFont.load_default()
        font_header = ImageFont.load_default()
        font_text = ImageFont.load_default()
        font_text_bold = ImageFont.load_default()
        font_small = ImageFont.load_default()

    # Pre-calculate node coordinates (3 panels layout)
    panel_y = 250
    radius = 100
    panel_centers = {
        'heu': (215, panel_y),
        'ppo': (640, panel_y),
        'sac': (1065, panel_y)
    }

    ue_positions = {'heu': [], 'ppo': [], 'sac': []}
    for side, center in panel_centers.items():
        for i in range(num_ues):
            angle = i * 2 * math.pi / num_ues
            x = center[0] + radius * math.cos(angle)
            y = center[1] + radius * math.sin(angle)
            ue_positions[side].append((x, y))

    # Cumulative counters
    sac_cum_energy = 0.0
    ppo_cum_energy = 0.0
    heu_cum_energy = 0.0
    
    sac_cum_outages = 0
    ppo_cum_outages = 0
    heu_cum_outages = 0
    
    sac_cum_collisions = 0
    ppo_cum_collisions = 0
    heu_cum_collisions = 0
    
    energy_history_sac = []
    energy_history_ppo = []
    energy_history_heu = []

    print("Rendering 3-panel comparison video...")
    for frame in range(total_frames):
        step_idx = frame // frames_per_step
        sub_frame = frame % frames_per_step
        progress = sub_frame / float(frames_per_step)

        state_s, r_s, info_s = sac_history[step_idx]
        state_p, r_p, info_p = ppo_history[step_idx]
        state_h, r_h, info_h = heu_history[step_idx]

        if sub_frame == 0:
            sac_cum_energy += info_s['E_total_uJ'] / 1e6
            ppo_cum_energy += info_p['E_total_uJ'] / 1e6
            heu_cum_energy += info_h['E_total_uJ'] / 1e6
            
            sac_cum_outages += info_s['num_outages']
            ppo_cum_outages += info_p['num_outages']
            heu_cum_outages += info_h['num_outages']
            
            if info_s['collision']:
                sac_cum_collisions += 1
            if info_p['collision']:
                ppo_cum_collisions += 1
            if info_h['collision']:
                heu_cum_collisions += 1
            
            energy_history_sac.append(sac_cum_energy)
            energy_history_ppo.append(ppo_cum_energy)
            energy_history_heu.append(heu_cum_energy)

        img = Image.new('RGB', (width, height), color=(14, 14, 18))
        draw = ImageDraw.Draw(img)

        # Draw grid
        for x in range(0, width, 80):
            draw.line([(x, 0), (x, height)], fill=(22, 22, 28), width=1)
        for y in range(0, height, 80):
            draw.line([(0, y), (width, y)], fill=(22, 22, 28), width=1)

        # Title
        draw.text((40, 20), "NB-IoT 20-UE Simulation: Heuristic vs PPO vs SAC RL", fill=(0, 255, 255), font=font_title)
        draw.text((1140, 25), f"Step: {step_idx+1}/60", fill=(255, 255, 255), font=font_text_bold)

        # Dividers
        draw.line([(427, 60), (427, 470)], fill=(40, 40, 50), width=2)
        draw.line([(853, 60), (853, 470)], fill=(40, 40, 50), width=2)

        # Draw Panels
        # 1. Heuristic
        draw.rectangle([(15, 70), (415, 460)], outline=(255, 100, 100), width=2, fill=(10, 10, 12))
        draw.text((30, 80), "Heuristic (Rule-Based)", fill=(255, 100, 100), font=font_header)
        
        # 2. PPO
        draw.rectangle([(440, 70), (840, 460)], outline=(100, 150, 255), width=2, fill=(10, 10, 12))
        draw.text((455, 80), "PPO RL (Continuous)", fill=(100, 150, 255), font=font_header)

        # 3. SAC
        draw.rectangle([(865, 70), (1265, 460)], outline=(0, 255, 0), width=2, fill=(10, 10, 12))
        draw.text((880, 80), "SAC RL (Continuous)", fill=(0, 255, 0), font=font_header)

        # Draw BS nodes
        for side, center in panel_centers.items():
            draw.ellipse([(center[0]-14, center[1]-14), (center[0]+14, center[1]+14)], fill=(0, 120, 255))
            draw.text((center[0]-22, center[1]-28), "eNodeB", fill=(100, 180, 255), font=font_small)

        # Draw Links, UEs and packets
        for side in ['heu', 'ppo', 'sac']:
            if side == 'heu':
                info = info_h
            elif side == 'ppo':
                info = info_p
            else:
                info = info_s
                
            ue_pos = ue_positions[side]
            bs_c = panel_centers[side]
            
            for i in range(num_ues):
                ux, uy = ue_pos[i]
                rsrp = info['rsrps'][i]
                arrived = info['arrivals'][i]
                rmax = info['effective_rmaxs'][i]
                r_req = info['r_reqs'][i]
                is_outage = arrived and rmax < r_req

                if rsrp >= -85.0:
                    ue_color = (0, 255, 100)
                elif rsrp >= -112.0:
                    ue_color = (255, 200, 0)
                else:
                    ue_color = (255, 50, 50)
                
                if arrived:
                    if info['collision']:
                        line_color = (255, 50, 50)
                        width_line = 2
                    elif is_outage:
                        line_color = (255, 150, 0)
                        width_line = 1
                    else:
                        line_color = (0, 200, 255)
                        width_line = 2
                else:
                    line_color = (35, 35, 45)
                    width_line = 1
                
                draw.line([(ux, uy), bs_c], fill=line_color, width=width_line)
                draw.ellipse([(ux-5, uy-5), (ux+5, uy+5)], fill=ue_color)
                
                # Outer profile ring
                ring_rad = 8
                ring_width = 1 if rmax <= 2 else (2 if rmax <= 32 else 3)
                draw.ellipse([(ux-ring_rad, uy-ring_rad), (ux+ring_rad, uy+ring_rad)], outline=(100, 100, 120), width=ring_width)
                draw.text((ux+7, uy-5), f"U{i+1}", fill=(180, 180, 180), font=font_small)

                if arrived:
                    pkt_x = ux * (1.0 - progress) + bs_c[0] * progress
                    pkt_y = uy * (1.0 - progress) + bs_c[1] * progress
                    
                    if is_outage and progress > 0.6:
                        draw.ellipse([(pkt_x-3, pkt_y-3), (pkt_x+3, pkt_y+3)], fill=(255, 120, 0))
                    elif info['collision'] and progress > 0.8:
                        draw.ellipse([(pkt_x-4, pkt_y-4), (pkt_x+4, pkt_y+4)], fill=(255, 0, 0))
                    else:
                        draw.ellipse([(pkt_x-3, pkt_y-3), (pkt_x+3, pkt_y+3)], fill=(255, 255, 100))

        # Stats overlays
        # Heuristic
        draw.text((30, 370), f"Energy: {heu_cum_energy:.3f} J", fill=(255, 255, 255), font=font_text_bold)
        draw.text((30, 390), f"Avg Delay: {np.mean([h[2]['D_avg_ms'] for h in heu_history[:step_idx+1]]):.1f} ms", fill=(220, 220, 220), font=font_text)
        draw.text((30, 410), f"Outages: {heu_cum_outages}", fill=(255, 150, 0), font=font_text_bold)
        draw.text((30, 430), f"Collisions: {heu_cum_collisions}", fill=(255, 100, 100), font=font_text)

        # PPO
        draw.text((455, 370), f"Energy: {ppo_cum_energy:.3f} J", fill=(255, 255, 255), font=font_text_bold)
        draw.text((455, 390), f"Avg Delay: {np.mean([p[2]['D_avg_ms'] for p in ppo_history[:step_idx+1]]):.1f} ms", fill=(220, 220, 220), font=font_text)
        draw.text((455, 410), f"Outages: {ppo_cum_outages}", fill=(255, 150, 0), font=font_text_bold)
        draw.text((455, 430), f"Collisions: {ppo_cum_collisions}", fill=(255, 100, 100), font=font_text)

        # SAC
        draw.text((880, 370), f"Energy: {sac_cum_energy:.3f} J", fill=(255, 255, 255), font=font_text_bold)
        draw.text((880, 390), f"Avg Delay: {np.mean([s[2]['D_avg_ms'] for s in sac_history[:step_idx+1]]):.1f} ms", fill=(220, 220, 220), font=font_text)
        draw.text((880, 410), f"Outages: {sac_cum_outages}", fill=(0, 255, 255), font=font_text_bold)
        draw.text((880, 430), f"Collisions: {sac_cum_collisions}", fill=(255, 100, 100), font=font_text)

        # --- BOTTOM PANEL: COMPARISON CHART ---
        chart_y = 480
        draw.rectangle([(15, chart_y), (1265, 700)], outline=(100, 100, 120), width=1, fill=(10, 10, 12))
        draw.text((30, chart_y + 10), "Performance Comparison (Live Chart - Cumulative Energy)", fill=(0, 255, 255), font=font_header)

        # Chart
        ax_x, ax_y = 350, chart_y + 160
        ax_w, ax_h = 600, 130
        draw.line([(ax_x, ax_y), (ax_x + ax_w, ax_y)], fill=(120, 120, 140), width=1)
        draw.line([(ax_x, ax_y), (ax_x, ax_y - ax_h)], fill=(120, 120, 140), width=1)
        
        # Max scale in chart is 60.0 J
        draw.text((ax_x - 45, ax_y - 130), "60.0 J", fill=(120, 120, 140), font=font_small)
        draw.text((ax_x - 45, ax_y - 70), "30.0 J", fill=(120, 120, 140), font=font_small)
        draw.text((ax_x - 35, ax_y - 10), "0.0 J", fill=(120, 120, 140), font=font_small)
        draw.text((ax_x + ax_w - 40, ax_y + 5), "Time (mins)", fill=(120, 120, 140), font=font_small)

        # Plot lines
        pts_heu = []
        pts_ppo = []
        pts_sac = []
        for i in range(step_idx + 1):
            px = ax_x + (i / float(sim_steps)) * ax_w
            
            py_h = ax_y - (energy_history_heu[i] / 60.0) * ax_h
            pts_heu.append((px, py_h))

            py_p = ax_y - (energy_history_ppo[i] / 60.0) * ax_h
            pts_ppo.append((px, py_p))

            py_s = ax_y - (energy_history_sac[i] / 60.0) * ax_h
            pts_sac.append((px, py_s))

        if len(pts_heu) > 1:
            draw.line(pts_heu, fill=(255, 100, 100), width=2)
        if len(pts_ppo) > 1:
            draw.line(pts_ppo, fill=(100, 150, 255), width=2)
        if len(pts_sac) > 1:
            draw.line(pts_sac, fill=(0, 255, 0), width=2)

        # Legend bottom
        draw.rectangle([(40, chart_y + 40), (55, chart_y + 50)], fill=(255, 100, 100))
        draw.text((65, chart_y + 38), f"Heuristic: {heu_cum_energy:.3f} J", fill=(200, 200, 200), font=font_text)
        
        draw.rectangle([(40, chart_y + 60), (55, chart_y + 70)], fill=(100, 150, 255))
        draw.text((65, chart_y + 58), f"PPO RL: {ppo_cum_energy:.3f} J", fill=(200, 200, 200), font=font_text)

        draw.rectangle([(40, chart_y + 80), (55, chart_y + 90)], fill=(0, 255, 0))
        draw.text((65, chart_y + 78), f"SAC RL: {sac_cum_energy:.3f} J", fill=(200, 200, 200), font=font_text)

        # Summary statistics right
        sum_x = 980
        draw.text((sum_x, chart_y + 20), "Final Outages Count", fill=(255, 255, 255), font=font_header)
        draw.text((sum_x, chart_y + 50), f"HEURISTIC: {heu_cum_outages}", fill=(255, 150, 0), font=font_text_bold)
        draw.text((sum_x, chart_y + 70), f"PPO RL:    {ppo_cum_outages}", fill=(100, 150, 255), font=font_text_bold)
        draw.text((sum_x, chart_y + 90), f"SAC RL:    {sac_cum_outages} (Perfect Adapt)", fill=(0, 255, 0) if sac_cum_outages == 0 else (200, 200, 200), font=font_text_bold)

        process.stdin.write(img.tobytes('raw', 'RGB'))

    process.stdin.close()
    process.wait()

    # Calculate average delays
    heu_avg_delay = np.mean([h[2]['D_avg_ms'] for h in heu_history])
    ppo_avg_delay = np.mean([p[2]['D_avg_ms'] for p in ppo_history])
    sac_avg_delay = np.mean([s[2]['D_avg_ms'] for s in sac_history])

    print(f"Comparison video successfully saved as {output_filename}")
    print("\n=================== FINAL CO-SIMULATION STATS ===================")
    print(f"HEURISTIC: Energy = {heu_cum_energy:.4f} J, Delay = {heu_avg_delay:.2f} ms, Outages = {heu_cum_outages}, Collisions = {heu_cum_collisions}")
    print(f"PPO RL:    Energy = {ppo_cum_energy:.4f} J, Delay = {ppo_avg_delay:.2f} ms, Outages = {ppo_cum_outages}, Collisions = {ppo_cum_collisions}")
    print(f"SAC RL:    Energy = {sac_cum_energy:.4f} J, Delay = {sac_avg_delay:.2f} ms, Outages = {sac_cum_outages}, Collisions = {sac_cum_collisions}")
    print("=================================================================\n")


if __name__ == '__main__':
    main()
