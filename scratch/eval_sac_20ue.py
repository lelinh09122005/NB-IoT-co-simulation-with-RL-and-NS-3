import gymnasium as gym
import numpy as np
from env import NBiotEnergyEnv
from stable_baselines3 import SAC

def main():
    print("Initializing environment for 20 UEs with dynamic channel and traffic...")
    env = NBiotEnergyEnv(num_ues=20, continuous=True, dynamic_channel=True, dynamic_traffic=True)
    
    model_path = "sac_20ue_30k"
    print(f"Loading trained SAC model from '{model_path}.zip'...")
    try:
        model = SAC.load(model_path, env=env)
        print("Model loaded successfully!")
    except Exception as e:
        print(f"Error loading model: {e}")
        return

    print("Evaluating model over 20 episodes...")
    rewards = []
    energies = []
    latencies = []
    collisions = []
    outages = []

    for ep in range(20):
        obs, info = env.reset()
        done = False
        ep_reward = 0.0
        while not done:
            action, _states = model.predict(obs, deterministic=True)
            obs, reward, terminated, truncated, info = env.step(action)
            ep_reward += reward
            
            energies.append(info.get('E_total_uJ', 0.0))
            latencies.append(info.get('D_avg_ms', 0.0))
            collisions.append(1.0 if info['collision'] else 0.0)
            outages.append(info.get('num_outages', 0.0))
            
            done = terminated or truncated
        rewards.append(ep_reward)
        print(f"Episode {ep+1}: Reward = {ep_reward:.2f}, Avg Delay = {np.mean(latencies[-100:]):.2f} ms, Avg Energy = {np.mean(energies[-100:]) / 1000.0:.2f} mJ")

    step_outages = [1.0 if o > 0 else 0.0 for o in outages]
    print("\n=================== VERIFICATION RESULTS ===================")
    print(f"Average Reward: {np.mean(rewards):.2f}")
    print(f"Average Energy per step: {np.mean(energies) / 1000.0:.4f} mJ")
    print(f"Average Latency: {np.mean(latencies):.2f} ms")
    print(f"Collision Rate: {np.mean(collisions) * 100.0:.2f}%")
    print(f"Outage Rate (steps with >=1 outage): {np.mean(step_outages) * 100.0:.2f}%")
    print(f"Average Outages per step: {np.mean(outages):.2f}")
    print("=============================================================")

if __name__ == "__main__":
    main()
