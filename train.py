import gymnasium as gym
import numpy as np
import time
import os
import argparse
from env import NBiotEnergyEnv

try:
    from stable_baselines3 import DQN, PPO, SAC
    SB3_AVAILABLE = True
except ImportError:
    SB3_AVAILABLE = False


def evaluate_model(model, env, num_episodes=50):
    rewards = []
    energies = []
    latencies = []
    collisions = []
    outages = []

    for _ in range(num_episodes):
        obs, info = env.reset()
        done = False
        ep_reward = 0.0
        while not done:
            action, _states = model.predict(obs, deterministic=True)
            obs, reward, terminated, truncated, info = env.step(action)
            ep_reward += reward
            
            if 'E_total_uJ' in info:
                energies.append(info['E_total_uJ'])
            elif 'E1_uJ' in info and 'E2_uJ' in info:
                energies.append(info['E1_uJ'] + info['E2_uJ'])
            else:
                energies.append(0.0)

            if 'D_avg_ms' in info:
                latencies.append(info['D_avg_ms'])
            elif 'D1_ms' in info and 'D2_ms' in info:
                latencies.append((info['D1_ms'] + info['D2_ms']) / 2.0)
            else:
                latencies.append(0.0)

            collisions.append(1.0 if info['collision'] else 0.0)
            
            if 'num_outages' in info:
                outages.append(info['num_outages'])
            else:
                outages.append(0.0)
            
            done = terminated or truncated
        rewards.append(ep_reward)

    step_outages = [1.0 if o > 0 else 0.0 for o in outages]
    return {
        'avg_reward': np.mean(rewards),
        'avg_energy_mJ': np.mean(energies) / 1000.0,
        'avg_latency_ms': np.mean(latencies),
        'collision_rate': np.mean(collisions) * 100.0,
        'outage_rate': np.mean(step_outages) * 100.0,
        'outage_rate_per_ue': np.mean(outages) / env.num_ues * 100.0
    }


def evaluate_static_policy(env, action, num_episodes=50):
    rewards = []
    energies = []
    latencies = []
    collisions = []
    outages = []

    for _ in range(num_episodes):
        obs, info = env.reset()
        done = False
        ep_reward = 0.0
        while not done:
            obs, reward, terminated, truncated, info = env.step(action)
            ep_reward += reward
            
            if 'E_total_uJ' in info:
                energies.append(info['E_total_uJ'])
            elif 'E1_uJ' in info and 'E2_uJ' in info:
                energies.append(info['E1_uJ'] + info['E2_uJ'])
            else:
                energies.append(0.0)

            if 'D_avg_ms' in info:
                latencies.append(info['D_avg_ms'])
            elif 'D1_ms' in info and 'D2_ms' in info:
                latencies.append((info['D1_ms'] + info['D2_ms']) / 2.0)
            else:
                latencies.append(0.0)

            collisions.append(1.0 if info['collision'] else 0.0)
            
            if 'num_outages' in info:
                outages.append(info['num_outages'])
            else:
                outages.append(0.0)
                
            done = terminated or truncated
        rewards.append(ep_reward)

    step_outages = [1.0 if o > 0 else 0.0 for o in outages]
    return {
        'avg_reward': np.mean(rewards),
        'avg_energy_mJ': np.mean(energies) / 1000.0,
        'avg_latency_ms': np.mean(latencies),
        'collision_rate': np.mean(collisions) * 100.0,
        'outage_rate': np.mean(step_outages) * 100.0,
        'outage_rate_per_ue': np.mean(outages) / env.num_ues * 100.0
    }


def evaluate_5_profile_heuristic(env, num_episodes=50):
    rewards = []
    energies = []
    latencies = []
    collisions = []
    outages = []

    for _ in range(num_episodes):
        obs, info = env.reset()
        done = False
        ep_reward = 0.0
        
        while not done:
            p_selected = []
            for i in range(env.num_ues):
                t = obs[i * 4]
                
                # Traffic-based base profile
                if t < 60.0:
                    p_sel = 4
                elif t < 300.0:
                    p_sel = 3
                elif t < 600.0:
                    p_sel = 2
                elif t < 1200.0:
                    p_sel = 1
                else:
                    p_sel = 0
                
                p_selected.append(p_sel)
                
            # Construct discrete action
            if env.num_ues == 2:
                action = p_selected[1] * 5 + p_selected[0]
            else:
                action = 0
                action_base = 1
                for i in range(env.num_ues):
                    action += p_selected[i] * action_base
                    action_base *= 5
                    
            next_obs, reward, terminated, truncated, info = env.step(action)
            ep_reward += reward
            
            if 'E_total_uJ' in info:
                energies.append(info['E_total_uJ'])
            elif 'E1_uJ' in info and 'E2_uJ' in info:
                energies.append(info['E1_uJ'] + info['E2_uJ'])
            else:
                energies.append(0.0)

            if 'D_avg_ms' in info:
                latencies.append(info['D_avg_ms'])
            elif 'D1_ms' in info and 'D2_ms' in info:
                latencies.append((info['D1_ms'] + info['D2_ms']) / 2.0)
            else:
                latencies.append(0.0)

            collisions.append(1.0 if info['collision'] else 0.0)
            
            if 'num_outages' in info:
                outages.append(info['num_outages'])
            else:
                outages.append(0.0)
                
            obs = next_obs
            done = terminated or truncated
        rewards.append(ep_reward)

    step_outages = [1.0 if o > 0 else 0.0 for o in outages]
    return {
        'avg_reward': np.mean(rewards),
        'avg_energy_mJ': np.mean(energies) / 1000.0,
        'avg_latency_ms': np.mean(latencies),
        'collision_rate': np.mean(collisions) * 100.0,
        'outage_rate': np.mean(step_outages) * 100.0,
        'outage_rate_per_ue': np.mean(outages) / env.num_ues * 100.0
    }


def get_static_action(profile_idx, num_ues):
    if num_ues <= 5:
        action = 0
        action_base = 1
        for _ in range(num_ues):
            action += profile_idx * action_base
            action_base *= 5
        return action
    else:
        return np.array([profile_idx] * num_ues)


def main():
    parser = argparse.ArgumentParser(description="Mô phỏng và Huấn luyện thích ứng các tham số liên lạc NB-IoT")
    parser.add_argument("-u", "--ues", type=int, default=2, help="Số lượng thiết bị đầu cuối UEs (Mặc định: 2)")
    parser.add_argument("-m", "--model", type=str, default="sac", choices=["sac", "dqn", "ppo"],
                        help="Thuật toán huấn luyện: sac, dqn, ppo (Mặc định: sac)")
    parser.add_argument("-e", "--env", type=str, default="dynamic", choices=["static", "dynamic"],
                        help="Kiểu môi trường: static (tĩnh), dynamic (động - biến đổi RSRP & tải) (Mặc định: dynamic)")
    parser.add_argument("-t", "--timesteps", type=int, default=30000, help="Tổng số bước huấn luyện (Mặc định: 30000)")
    parser.add_argument("--quick", action="store_true", help="Chạy thử nghiệm nhanh với 1000 bước huấn luyện")
    parser.add_argument("--save", type=str, default=None, help="Đường dẫn lưu mô hình (Mặc định tự sinh theo cấu hình)")
    parser.add_argument("--eval-episodes", type=int, default=50, help="Số episodes đánh giá so sánh (Mặc định: 50)")
    args = parser.parse_args()

    if not SB3_AVAILABLE:
        print("Lỗi: stable-baselines3 hoặc PyTorch chưa được cài đặt.")
        print("Vui lòng chạy: pip install stable-baselines3 gymnasium torch")
        return

    import torch
    torch.set_num_threads(1)

    ues = args.ues
    model_choice = args.model.lower()
    env_type = args.env.lower()
    is_dynamic = (env_type == "dynamic")
    
    timesteps = 1000 if args.quick else args.timesteps
    save_path = args.save if args.save else f"{model_choice}_{ues}ue_{env_type}"

    print("====================================================================")
    print("      BẮT ĐẦU QUÁ TRÌNH HUẤN LUYỆN NB-IoT ADAPTIVE AGENT")
    print("====================================================================")
    print(f" - Số lượng UEs:     {ues}")
    print(f" - Thuật toán:       {model_choice.upper()}")
    print(f" - Môi trường:       {env_type.upper()}")
    print(f" - Bước huấn luyện:  {timesteps}")
    print(f" - Tệp lưu mô hình:  {save_path}.zip")
    print("====================================================================")

    # 1. Khởi tạo môi trường
    is_continuous = (model_choice in ["sac", "ppo"])
    
    print("\n[1/3] Khởi tạo môi trường NBiotEnergyEnv...")
    env = NBiotEnergyEnv(num_ues=ues, continuous=is_continuous, 
                         dynamic_channel=is_dynamic, dynamic_traffic=is_dynamic)

    # 2. Khởi tạo và huấn luyện Agent
    print(f"\n[2/3] Đang khởi tạo và huấn luyện mô hình {model_choice.upper()}...")
    start_time = time.time()
    
    if model_choice == "sac":
        model = SAC("MlpPolicy", env, verbose=1, learning_rate=3e-4, buffer_size=50000, 
                    learning_starts=1000, batch_size=64, tau=0.005, gamma=0.99)
    elif model_choice == "ppo":
        model = PPO("MlpPolicy", env, verbose=1, learning_rate=3e-4, n_steps=2048, 
                    batch_size=64, n_epochs=10, gamma=0.99, gae_lambda=0.95, clip_range=0.2)
    elif model_choice == "dqn":
        model = DQN("MlpPolicy", env, verbose=1, learning_rate=1e-3, buffer_size=10000, 
                    learning_starts=1000, batch_size=64, exploration_fraction=0.1, 
                    exploration_final_eps=0.02, target_update_interval=500)
    
    model.learn(total_timesteps=timesteps)
    train_time = time.time() - start_time
    print(f"\nHuấn luyện hoàn thành trong {train_time:.2f} giây.")

    print(f"Đang lưu mô hình tại: {save_path}.zip")
    model.save(save_path)

    # 3. Đánh giá và so sánh hiệu năng
    print(f"\n[3/3] Bắt đầu đánh giá hiệu năng trên {args.eval_episodes} episodes...")
    
    # Tạo môi trường đánh giá tương ứng
    env_eval_rl = env
    env_eval_disc = NBiotEnergyEnv(num_ues=ues, continuous=False, 
                                   dynamic_channel=is_dynamic, dynamic_traffic=is_dynamic)
    
    print(" - Đang đánh giá mô hình RL đã huấn luyện...")
    rl_res = evaluate_model(model, env_eval_rl, num_episodes=args.eval_episodes)
    
    print(" - Đang đánh giá chính sách Heuristic chuyển mức động...")
    heu_res = evaluate_5_profile_heuristic(env_eval_disc, num_episodes=args.eval_episodes)
    
    print(" - Đang đánh giá các cấu hình tĩnh (Static Baselines)...")
    static_res = {}
    static_profiles = {
        'P0 (Ultra Saving)': 0,
        'P1 (Standard)': 1,
        'P2 (Active/Coverage)': 2,
        'P3 (Heavy Coverage)': 3,
        'P4 (Deep Coverage)': 4
    }
    for name, p_idx in static_profiles.items():
        action = get_static_action(p_idx, ues)
        static_res[name] = evaluate_static_policy(env_eval_disc, action, num_episodes=args.eval_episodes)

    # In kết quả so sánh
    col_width_name = 32
    col_reward = 18
    col_energy = 22
    col_latency = 18
    col_collision = 20
    col_outage = 22

    result_str = "\n" + "=" * 135 + "\n"
    result_str += f" BẢNG SO SÁNH HIỆU NĂNG - QUY MÔ {ues} UEs - MÔI TRƯỜNG {env_type.upper()}\n"
    result_str += "=" * 135 + "\n"
    result_str += (f"{'Thuật toán / Cấu hình':<{col_width_name}}"
                   f"{'Phần thưởng TB':<{col_reward}}"
                   f"{'Năng lượng TB (mJ)':<{col_energy}}"
                   f"{'Độ trễ TB (ms)':<{col_latency}}"
                   f"{'Tỉ lệ va chạm (%)':<{col_collision}}"
                   f"{'Tỉ lệ truyền lỗi/UE (%)':<{col_outage}}\n")
    result_str += "-" * 135 + "\n"
    
    # RL Model
    rl_collision = f"{rl_res['collision_rate']:.2f}%"
    rl_outage = f"{rl_res['outage_rate_per_ue']:.2f}%"
    result_str += (f"{f'RL Model ({model_choice.upper()})':<{col_width_name}}"
                   f"{rl_res['avg_reward']:<{col_reward}.2f}"
                   f"{rl_res['avg_energy_mJ']:<{col_energy}.2f}"
                   f"{rl_res['avg_latency_ms']:<{col_latency}.2f}"
                   f"{rl_collision:<{col_collision}}"
                   f"{rl_outage:<{col_outage}}\n")
    result_str += "-" * 135 + "\n"
    
    # Heuristic
    heu_collision = f"{heu_res['collision_rate']:.2f}%"
    heu_outage = f"{heu_res['outage_rate_per_ue']:.2f}%"
    result_str += (f"{'Heuristic (5-profile step)':<{col_width_name}}"
                   f"{heu_res['avg_reward']:<{col_reward}.2f}"
                   f"{heu_res['avg_energy_mJ']:<{col_energy}.2f}"
                   f"{heu_res['avg_latency_ms']:<{col_latency}.2f}"
                   f"{heu_collision:<{col_collision}}"
                   f"{heu_outage:<{col_outage}}\n")
    result_str += "-" * 135 + "\n"
    
    # Static Baselines
    for name, res in static_res.items():
        st_col = f"{res['collision_rate']:.2f}%"
        st_out = f"{res['outage_rate_per_ue']:.2f}%"
        result_str += (f"{f'Static {name}':<{col_width_name}}"
                       f"{res['avg_reward']:<{col_reward}.2f}"
                       f"{res['avg_energy_mJ']:<{col_energy}.2f}"
                       f"{res['avg_latency_ms']:<{col_latency}.2f}"
                       f"{st_col:<{col_collision}}"
                       f"{st_out:<{col_outage}}\n")
    result_str += "=" * 135 + "\n"

    print(result_str)

    # Ghi kết quả so sánh vào file
    output_filename = f"comparison_{model_choice}_{ues}ue_{env_type}.txt"
    with open(output_filename, "w", encoding="utf-8") as f:
        f.write(result_str)
    print(f"Đã lưu kết quả so sánh tại file: {output_filename}")


if __name__ == "__main__":
    main()
