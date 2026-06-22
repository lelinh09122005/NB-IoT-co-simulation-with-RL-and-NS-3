import gymnasium as gym
from gymnasium import spaces
import numpy as np
import math

class NBiotEnergyEnv(gym.Env):
    metadata = {"render_modes": ["human"]}

    def __init__(self, num_ues=2, continuous=False, dynamic_channel=False, dynamic_traffic=False):
        super(NBiotEnergyEnv, self).__init__()
        self.num_ues = num_ues
        self.continuous = continuous
        self.dynamic_channel = dynamic_channel
        self.dynamic_traffic = dynamic_traffic

        # State Space: for each UE we have 4 features:
        # [time_since_last, buffer, rsrp, battery]
        # Total size: 4 * num_ues
        low_list = []
        high_list = []
        for _ in range(self.num_ues):
            low_list.extend([0.0, 0.0, -140.0, 0.0])
            high_list.extend([86400.0, 1024.0, -60.0, 5.0])
            
        low = np.array(low_list, dtype=np.float32)
        high = np.array(high_list, dtype=np.float32)
        self.observation_space = spaces.Box(low=low, high=high, dtype=np.float32)

        # Profile list:
        self.profiles = [
            {'T_inactivity': 2.0,  'T_active': 30.0,  'R_max': 1},   # Ultra Saving
            {'T_inactivity': 5.0,  'T_active': 60.0,  'R_max': 2},   # Standard
            {'T_inactivity': 10.0, 'T_active': 120.0, 'R_max': 8},   # Active/Coverage
            {'T_inactivity': 20.0, 'T_active': 180.0, 'R_max': 32},  # Heavy Coverage
            {'T_inactivity': 40.0, 'T_active': 300.0, 'R_max': 64}   # Deep Coverage
        ]

        if self.continuous:
            # 3 variables per UE: [inactivity, active, rmax_index] mapped from [-1, 1]
            self.action_space = spaces.Box(low=-1.0, high=1.0, shape=(3 * self.num_ues,), dtype=np.float32)
        else:
            # Discrete: combinations of profiles
            if self.num_ues <= 5:
                self.action_space = spaces.Discrete(5 ** self.num_ues)
            else:
                self.action_space = spaces.MultiDiscrete([5] * self.num_ues)

        # Environment constants (Device A from Table VI)
        self.pow_lvl = {
            'TX': 731.0,      # mW
            'RX': 215.0,      # mW
            'ULgap': 128.4,   # mW
            'Pi': 17.8,       # mW
            'Ps': 0.01414,    # mW (14.14 uW)
            'PIDRXsync': 34.5 # mW
        }

        # Timers & physical constants
        self.T_sync = 547.5
        self.T_MIB_I = 103.0
        self.T_MIB_RX = 8.0
        self.T_RAPeriod = 640.0
        self.T_PRE = 5.6
        self.T_wDC2US = 8.0
        self.T_wDC2DS = 5.0
        self.T_ACK_k0 = 13.0
        self.T_PeriodBSR = 8.0
        self.T_DRXi = 2.0
        self.T_LC = 2.048
        self.T_wIDRX = 1.1
        self.T_PC = 2.56
        self.T_PTW = 20.48
        self.T_eDRX = 81.92
        self.T_IDRXsync = 250.0
        self.H_RLCMAC = 32.0

        # Base traffic parameters (Poisson mean Inter-Arrival Time in seconds)
        if self.num_ues == 2:
            self.base_IATs = [15.0 * 60.0, 30.0 * 60.0]
        else:
            self.base_IATs = [15.0 * 60.0, 20.0 * 60.0, 30.0 * 60.0, 45.0 * 60.0, 60.0 * 60.0]
            if len(self.base_IATs) < self.num_ues:
                self.base_IATs = (self.base_IATs * (self.num_ues // len(self.base_IATs) + 1))[:self.num_ues]
            else:
                self.base_IATs = self.base_IATs[:self.num_ues]

        self.state = None
        self.steps = 0
        self.max_steps = 100

    def reset(self, seed=None, options=None):
        super().reset(seed=seed)
        self.steps = 0
        
        # Reset dynamic traffic parameter
        self.IAT_list = []
        for i, base in enumerate(self.base_IATs):
            if self.dynamic_traffic:
                if self.num_ues == 2 and i == 1:
                    rand_val = np.random.uniform(-360.0, 360.0)
                else:
                    rand_val = np.random.uniform(-180.0, 180.0)
                self.IAT_list.append(base + rand_val)
            else:
                self.IAT_list.append(base)

        # Reset signals (RSRP)
        state_list = []
        for i in range(self.num_ues):
            if self.dynamic_channel:
                init_rsrp = float(np.random.uniform(-130.0, -70.0))
            else:
                init_rsrp = -110.0
            state_list.extend([0.0, 0.0, init_rsrp, 5.0])
            
        self.state = np.array(state_list, dtype=np.float32)
        return self.state, {}

    def _get_params_from_action(self, action):
        ue_params = []
        if self.continuous:
            for i in range(self.num_ues):
                idx = i * 3
                ue_inact = float(np.clip((action[idx] + 1.0) / 2.0 * 38.0 + 2.0, 2.0, 40.0))
                ue_act = float(np.clip((action[idx+1] + 1.0) / 2.0 * 270.0 + 30.0, 30.0, 300.0))
                rmax_idx = int(np.clip((action[idx+2] + 1.0) / 2.0 * 5.0, 0.0, 4.0))
                ue_rmax = [1, 2, 8, 32, 64][rmax_idx]
                ue_params.append((ue_inact, ue_act, ue_rmax))
        else:
            is_iterable = False
            if isinstance(action, np.ndarray):
                if action.ndim > 0:
                    is_iterable = True
            elif hasattr(action, '__len__') or isinstance(action, (list, tuple)):
                is_iterable = True

            if is_iterable:
                for i in range(self.num_ues):
                    profile_idx = int(action[i])
                    p = self.profiles[profile_idx]
                    ue_params.append((p['T_inactivity'], p['T_active'], p['R_max']))
            else:
                temp = int(action)
                for _ in range(self.num_ues):
                    profile_idx = temp % 5
                    p = self.profiles[profile_idx]
                    ue_params.append((p['T_inactivity'], p['T_active'], p['R_max']))
                    temp = temp // 5
        return ue_params

    def _calculate_energy_delay(self, t_inact, t_active, r_max, packet_arrived):
        if not packet_arrived:
            epoch_duration = 60000.0
            E_sleep = self.pow_lvl['Ps'] * epoch_duration
            return E_sleep, 0.0

        pp = r_max * 2.0
        T_RX_dci = math.ceil(1.0 * (20.0/14.0 - 1.0)) + 1.0
        T_RX_dci_CSS = math.ceil(r_max * (20.0/14.0 - 1.0)) + r_max

        E_rx_dci_CSS = self.pow_lvl['RX'] * T_RX_dci_CSS
        E_rx_dci_USS = self.pow_lvl['RX'] * T_RX_dci

        N_RU_forced = 4
        T_TX_req = 1 * N_RU_forced * 8.0 * 2
        E_tx_req = self.pow_lvl['TX'] * T_TX_req

        N_seg_setCmp = math.ceil(864 / (568 - self.H_RLCMAC))
        T_TX_setCmp = 1 * 10 * 8.0 * N_seg_setCmp
        E_tx_setCmp = self.pow_lvl['TX'] * T_TX_setCmp

        T_TX_rlcACK = 1 * 10 * 8.0 * 1
        E_tx_rlcACK = self.pow_lvl['TX'] * T_TX_rlcACK

        def get_t_rx_dl(l_y):
            return math.ceil(1 * 10 * 1 * (20.0/14.0 - 1.0)) + 10

        T_rx_rar = get_t_rx_dl(256)
        E_rx_rar = self.pow_lvl['RX'] * T_rx_rar
        E_rx_set = self.pow_lvl['RX'] * get_t_rx_dl(80)
        E_rx_accept = self.pow_lvl['RX'] * get_t_rx_dl(120)
        E_rx_rel = self.pow_lvl['RX'] * get_t_rx_dl(16)

        T_tx_harq = 2.0
        E_tx_harq = self.pow_lvl['TX'] * T_tx_harq

        # 1. RA
        E_RA = (self.pow_lvl['Pi'] * (self.T_MIB_I + self.T_RAPeriod / 2.0) + 
                self.pow_lvl['RX'] * (self.T_sync + 8.0) + 
                self.pow_lvl['TX'] * 2.0 * self.T_PRE)
        D_RA = self.T_MIB_I + self.T_RAPeriod / 2.0 + self.T_sync + 8.0 + 2.0 * self.T_PRE

        # 2. CR
        t_wDC_cr = pp - ((T_RX_dci_CSS + self.T_wDC2DS + T_rx_rar) % pp)
        E_CR = (self.pow_lvl['Pi'] * (pp / 2.0 + self.T_wDC2DS + self.T_wDC2US + t_wDC_cr) + 
                E_rx_dci_CSS + E_rx_rar + E_tx_req)
        D_CR = pp / 2.0 + self.T_wDC2DS + self.T_wDC2US + t_wDC_cr + T_RX_dci_CSS + T_rx_rar + T_TX_req

        # 3. Connect
        t_wDC_set = pp - ((T_RX_dci + self.T_wDC2DS + T_rx_rar) % pp)
        t_wDC_setCmp = pp - ((T_RX_dci + self.T_wDC2US + T_TX_setCmp) % pp)
        t_wDC_accept = pp - ((T_RX_dci + self.T_wDC2DS + T_rx_rar) % pp)

        E_schCmp = (self.pow_lvl['Pi'] * (self.T_PeriodBSR * pp + self.T_RAPeriod / 2.0 + pp / 2.0 + 
                                         self.T_wDC2DS + 2.0 * self.T_wDC2US) + 
                    2.0 * E_rx_dci_USS + E_rx_rar + self.pow_lvl['TX'] * 2.0 * self.T_PRE + E_tx_req + E_tx_rlcACK)
        D_schCmp = (self.T_PeriodBSR * pp + self.T_RAPeriod / 2.0 + pp / 2.0 + 
                    self.T_wDC2DS + 2.0 * self.T_wDC2US + 
                    2.0 * T_RX_dci + T_rx_rar + 2.0 * self.T_PRE + T_TX_req + T_TX_rlcACK)

        E_Connect = (self.pow_lvl['Pi'] * (2.0 * self.T_wDC2DS + self.T_wDC2US + 2.0 * self.T_ACK_k0 + 
                                           t_wDC_set + t_wDC_setCmp + t_wDC_accept) + 
                     3.0 * E_rx_dci_USS + E_rx_rar + 2.0 * E_tx_harq + E_tx_setCmp + E_rx_rar + E_schCmp)
        D_Connect = (2.0 * self.T_wDC2DS + self.T_wDC2US + 2.0 * self.T_ACK_k0 + 
                     t_wDC_set + t_wDC_setCmp + t_wDC_accept + 
                     3.0 * T_RX_dci + T_rx_rar + 2.0 * T_tx_harq + T_TX_setCmp + T_rx_rar + D_schCmp)

        # 4. Inactive
        T_onD = min(math.floor((self.T_LC * 1000.0) / pp), self.T_PeriodBSR) * 8.0
        N_cycles_CDRX = round((t_inact * 1000.0 - self.T_DRXi * pp) / (self.T_LC * 1000.0))
        E_CDRX = (self.pow_lvl['Pi'] * N_cycles_CDRX * (self.T_LC * 1000.0 - T_onD) + 
                  self.pow_lvl['RX'] * (self.T_DRXi * pp + N_cycles_CDRX * T_onD))

        # I-DRX
        N_cycles_eDRX = math.floor((t_active * 1000.0) / (self.T_eDRX * 1000.0))
        N_cycles_IDRX = math.floor((self.T_PTW * 1000.0) / (self.T_PC * 1000.0))
        E_one_IDRX = (self.pow_lvl['Ps'] * (self.T_PC * 1000.0 - (8.0 + self.T_IDRXsync)) + 
                      self.pow_lvl['RX'] * 8.0 + 
                      self.pow_lvl['PIDRXsync'] * self.T_IDRXsync)
        E_IDRX = (N_cycles_eDRX * (self.pow_lvl['Ps'] * (self.T_eDRX * 1000.0 - self.T_PTW * 1000.0) + N_cycles_IDRX * E_one_IDRX) + 
                  self.pow_lvl['Ps'] * (t_active * 1000.0 - N_cycles_eDRX * self.T_eDRX * 1000.0))

        E_schRel = (self.pow_lvl['Pi'] * (self.T_PeriodBSR * pp + self.T_RAPeriod / 2.0 + pp / 2.0 + 
                                          self.T_wDC2DS + self.T_wDC2US) + 
                    E_rx_dci_USS + E_rx_rar + self.pow_lvl['TX'] * 2.0 * self.T_PRE + E_tx_req)
        D_schRel = (self.T_PeriodBSR * pp + self.T_RAPeriod / 2.0 + pp / 2.0 + 
                    self.T_wDC2DS + self.T_wDC2US + 
                    T_RX_dci + T_rx_rar + 2.0 * self.T_PRE + T_TX_req)

        E_Inactive = (E_CDRX + self.pow_lvl['Pi'] * (pp / 2.0 + self.T_wDC2DS + self.T_ACK_k0 + self.T_wIDRX * 1000.0) + 
                      E_rx_rel + E_tx_harq + E_schRel + E_IDRX)

        E_total = E_RA + E_CR + E_Connect + E_Inactive
        D_total = D_RA + D_CR + D_Connect

        return E_total, D_total

    def step(self, action):
        self.steps += 1
        
        # 1. Decode Action parameters for all UEs
        ue_params = self._get_params_from_action(action)

        # 2. Get coverage requirements for each UE based on RSRP
        outage_penalties_e = []
        outage_penalties_d = []
        effective_rmaxs = []
        r_reqs = []
        
        num_outages = 0
        for i in range(self.num_ues):
            rsrp = self.state[i * 4 + 2]
            
            # Coverage Enhancement levels (CE Levels)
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
            
            # Outage penalty applies only in dynamic channel mode
            if self.dynamic_channel and ue_rmax < r_req:
                eff_rmax = max(ue_rmax, r_req)
                outage_e = 5000.0
                outage_d = 4000.0
                num_outages += 1
                
            outage_penalties_e.append(outage_e)
            outage_penalties_d.append(outage_d)
            effective_rmaxs.append(eff_rmax)

        # 3. Simulate traffic arrivals during this epoch
        arrivals = []
        num_sending = 0
        for i in range(self.num_ues):
            prob_arrival = 1.0 - math.exp(-60.0 / self.IAT_list[i])
            arrived = np.random.rand() < prob_arrival
            arrivals.append(arrived)
            if arrived:
                num_sending += 1

        # 4. Compute collision probability
        if self.dynamic_traffic or self.num_ues > 2:
            sum_inverse_iat = sum(1.0 / iat for iat in self.IAT_list)
            base_rate = sum_inverse_iat * 1200.0 / self.num_ues
            prob_collision = float(np.clip(0.05 + 0.45 * base_rate, 0.05, 0.60))
            collision = num_sending >= 2 and (np.random.rand() < prob_collision)
        else:
            # Original 2-UE static env collision modeling
            collision = arrivals[0] and arrivals[1] and (np.random.rand() < 0.2)

        # 5. Calculate energy and delay for each UE
        E_list = []
        D_list = []
        for i in range(self.num_ues):
            ue_inact, ue_act, _ = ue_params[i]
            E, D = self._calculate_energy_delay(ue_inact, ue_act, effective_rmaxs[i], arrivals[i])
            
            if arrivals[i]:
                # Add retransmission outage penalty
                E += outage_penalties_e[i]
                D += outage_penalties_d[i]
                
                # Add collision penalty if occurs
                if collision:
                    E += 5000.0
                    D += 1280.0
                    
            E_list.append(E)
            D_list.append(D)

        # 6. Update observation state
        for i in range(self.num_ues):
            state_idx = i * 4
            if arrivals[i]:
                self.state[state_idx] = 0.0
                self.state[state_idx + 1] = 0.0
            else:
                self.state[state_idx] = min(self.state[state_idx] + 60.0, 86400.0)
                self.state[state_idx + 1] = 0.0

            # Dynamic RSRP random walk
            if self.dynamic_channel:
                self.state[state_idx + 2] = float(np.clip(self.state[state_idx + 2] + np.random.normal(0.0, 2.5), -140.0, -60.0))
            
            # Battery consumption
            self.state[state_idx + 3] = max(self.state[state_idx + 3] - E_list[i] * 2.778e-10, 0.0)

            # Random walk traffic
            if self.dynamic_traffic:
                if self.num_ues == 2:
                    lower_lim = 3.0 * 60.0 if i == 0 else 6.0 * 60.0
                    upper_lim = 45.0 * 60.0 if i == 0 else 90.0 * 60.0
                else:
                    lower_lim = 3.0 * 60.0
                    upper_lim = (15.0 * (i+1)) * 60.0
                self.IAT_list[i] = float(np.clip(self.IAT_list[i] + np.random.normal(0.0, 25.0), lower_lim, upper_lim))

        # 7. Reward calculation
        if self.num_ues == 2:
            penalty_1 = max(0.0, D_list[0] - 10000.0)
            penalty_2 = max(0.0, D_list[1] - 10000.0)
            reward = - ( (E_list[0] + E_list[1]) / 1e5 + 0.1 * (penalty_1 + penalty_2) / 1000.0 )
            if collision:
                reward -= 5.0
            if self.dynamic_channel:
                if arrivals[0] and ue_params[0][2] < r_reqs[0]:
                    reward -= 8.0
                if arrivals[1] and ue_params[1][2] < r_reqs[1]:
                    reward -= 8.0
        else:
            total_energy = sum(E_list)
            total_latency_penalty = sum(max(0.0, D - 10000.0) for D in D_list)
            reward = - ( total_energy / 7.5e4 + 0.1 * total_latency_penalty / 1000.0 )
            if collision:
                reward -= 5.0 * num_sending
            if self.dynamic_channel:
                reward -= 8.0 * num_outages

        # Check if battery died
        terminated = any(float(self.state[i * 4 + 3]) <= 0.0 for i in range(self.num_ues))
        truncated = self.steps >= self.max_steps

        # Package info
        info = {
            'collision': collision,
            'num_sending': num_sending,
            'num_outages': num_outages,
            'E_total_uJ': sum(E_list),
            'D_avg_ms': np.mean(D_list),
            'rsrps': [self.state[i * 4 + 2] for i in range(self.num_ues)],
            'r_reqs': r_reqs,
            'E_list': E_list,
            'D_list': D_list
        }
        if self.num_ues == 2:
            info.update({
                'E1_uJ': E_list[0],
                'E2_uJ': E_list[1],
                'D1_ms': D_list[0],
                'D2_ms': D_list[1],
                'arrived_1': arrivals[0],
                'arrived_2': arrivals[1]
            })
            if self.dynamic_channel:
                info.update({
                    'rsrp_1': self.state[2],
                    'rsrp_2': self.state[6],
                    'r_req_1': r_reqs[0],
                    'r_req_2': r_reqs[1]
                })

        return self.state, reward, bool(terminated), bool(truncated), info
