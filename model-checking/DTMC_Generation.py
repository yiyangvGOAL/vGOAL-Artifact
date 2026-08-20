def probability_adjustment(trans):
    # trans is only read here (a new dict is returned), so no defensive copy is needed.
    state_transition_probability={}
    for key in trans:
        P = 0
        for (s,p) in trans[key]:
            P=P+p
        if P == 1:
            state_transition_probability.update({key: trans[key]})
        else:
            state_distribution = []
            for (s, p) in trans[key]:
                state_distribution.append((s, p / P))
            state_transition_probability.update({key: state_distribution})

    return state_transition_probability
# Simulate an action based on the given probabilities
def simulate_action(action, action_probability):
    actions=[]
    for key in action_probability.keys():
        if action.startswith(key):
            actions.append(action.split("(")[0])
            break

    if actions==[]:
        return 1.0  # Default to the action itself with probability 1 if no probability is specified

    return action_probability[actions[0]]
def get_transition_probability(transition,action_probability):
    starting_state, actions, _ = transition
    total_probability = 1.0

    for action in actions:
        action_type = action.split(':')[-1].strip()
        probability = simulate_action(action_type,action_probability)
        total_probability *= probability

    return total_probability

def DTMC_Generation(system, transitions, properties, action_probability):
    state_action_probability={}
    # trans is a dictionary storing all next states of the current state with the corresponding probability.
    trans = {}
    for n in transitions:
        for key in n:
            transition=n[key]
            p= get_transition_probability(transition,action_probability)
            if n[key][0] not in trans.keys():

                trans.update({n[key][0]: [(n[key][2],p)]})
            else:
                t=n[key][0]
                trans[t].append((n[key][2],p))
    for key in trans:
        if len(trans[key]) > 1:
            for item in trans[key]:
                if item==(key, 1.0):
                    trans[key].remove(item)
    trans=probability_adjustment(trans)
    return system, transitions, properties, trans