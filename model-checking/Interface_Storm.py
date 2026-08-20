import copy

import TS_Generation as TG


# For a property P, find its key in the dictionary storing properties.
# dict_properties maps symbol -> (agent, p); this is the reverse lookup. Instead
# of scanning the whole dict for every property (O(|P|*|dict|), called once per
# state*agent), build a reverse index (agent, p) -> symbol once per dict and reuse
# it. `setdefault` keeps the first matching symbol, matching the original scan.
_symbol_rev_cache = {}


def symbol_property(agent, P, dict_properties):
    # dict_properties is append-only but may still be growing while this is called,
    # so key the cache on (identity, length) and rebuild when the dict has grown.
    n = len(dict_properties)
    entry = _symbol_rev_cache.get(id(dict_properties))
    if entry is None or entry[0] is not dict_properties or entry[1] != n:
        rev = {}
        for k, v in dict_properties.items():
            rev.setdefault(v, k)
        entry = (dict_properties, n, rev)
        _symbol_rev_cache[id(dict_properties)] = entry
    rev = entry[2]
    return [rev[(agent, p)] for p in P if (agent, p) in rev]


# Given a state, look up its mapped value in the state dictionary (O(1)).
def state_search(s, state_check):
    return state_check.get(s)


def state_map2(states):
    dict_state = {}
    count = 0
    for s in states:
        if s == 'I':
            dict_state.update({count: s})
        else:
            dict_state.update({count: s})
        count = count + 1
    return dict_state


# Map state to a number
def state_map(states):
    state_check = {}
    count = 0
    for s in states:
        if s == 'I':
            state_check.update({s: count})
        else:
            state_check.update({s: count})
        count = count + 1
    return state_check


def state_search2(s, state_check):
    for key in state_check:
        if state_check[key] == s:
            return key


def action_search(action, dict_actions):
    loop = len(action)
    i = 1
    result = "("
    for item in action:
        for key in dict_actions:
            if item == dict_actions[key]:
                if i < loop:
                    result = result + key + ','

                else:
                    result = result + key + ')'
                    return result
                break
        i = i + 1


def map_transition(transition, dict_state, dict_actions):
    return ((state_search2(transition[0], dict_state), action_search(transition[1], dict_actions),
             state_search2(transition[2], dict_state)))

def property_processing(properties, safety_properties, Fatal_Error_Messgaes, error_properties):
    #store all safety properties in a symbolic way
    safety_symbol_property = {}
    fatal_properties = {}
    E_properties = []
    property_dict = {}
    for key in properties:
        for agent in properties[key]:
            if agent not in property_dict.keys():
                property_dict.update({agent: []})
            for p in properties[key][agent]:
                if p not in property_dict[agent]:
                    property_dict[agent].append(p)
    # Store all properties in a dictionary, and assign a name to each property
    dict_properties = {}
    count_p = 1
    for agent in property_dict:
        for p in property_dict[agent]:
            dict_properties.update({"p" + str(count_p): (agent, p)})
            if agent in safety_properties.keys():
                if p in safety_properties[agent]:
                    if agent in safety_symbol_property.keys():
                        safety_symbol_property[agent].append("p" + str(count_p))
                    else:
                        safety_symbol_property.update({agent: ["p" + str(count_p)]})
            if p in Fatal_Error_Messgaes:
                if agent in fatal_properties.keys():
                    fatal_properties[agent].append("p" + str(count_p))
                else:
                    fatal_properties.update({agent: ["p" + str(count_p)]})
            if p in error_properties:
                E_properties.append("p" + str(count_p))

            count_p = count_p + 1
        # A dictionary store state and its proeprty in the symbolic way.
        s_properties_normal = {}

        for key in properties:
            s_properties_normal[key] = {}
            for agent in properties[key]:
                s_properties_normal[key][agent] = symbol_property(agent, properties[key][agent], dict_properties)
    return s_properties_normal,safety_symbol_property,fatal_properties,E_properties

# Simulate an action based on the given probabilities
def simulate_action(action, action_probability):
    actions = []
    for key in action_probability.keys():
        if action.startswith(key):
            actions.append(action.split("(")[0])
            break

    if actions == []:
        return 1.0  # Default to the action itself with probability 1 if no probability is specified

    return action_probability[actions[0]]


def get_transition_probability(transition, action_probability):
    starting_state, actions, _ = transition
    total_probability = 1.0

    for action in actions:
        action_type = action.split(':')[-1].strip()
        probability = simulate_action(action_type, action_probability)
        total_probability *= probability

    return total_probability


def probability_adjustment(trans):
    state_transition_probability = {}
    trans_copy = copy.deepcopy(trans)
    for key in trans_copy:
        P = 0
        for (s, p) in trans_copy[key]:
            P = P + p
        if P == 1:
            state_transition_probability.update({key: trans_copy[key]})
        else:
            state_distribution = []
            for (s, p) in trans_copy[key]:
                state_distribution.append((s, p / P))
            state_transition_probability.update({key: state_distribution})

    return state_transition_probability


def interface_generation(system, transitions, properties, trans,filenumber):
    property_dict = {}
    for key in properties:
        for agent in properties[key]:
            if agent not in property_dict.keys():
                property_dict.update({agent: []})
            for p in properties[key][agent]:
                if p not in property_dict[agent]:
                    property_dict[agent].append(p)
    # Store all properties in a dictionary, and assign a name to each property
    dict_properties = {}
    count_p = 1
    for agent in property_dict:
        for p in property_dict[agent]:
            dict_properties.update({"p" + str(count_p): (agent, p)})
            count_p = count_p + 1

    # A dictionary store state and its proeprty in the symbolic way.
    s_properties_normal = {}

    for key in properties:
        s_properties_normal[key] = {}
        for agent in properties[key]:
            s_properties_normal[key][agent] = symbol_property(agent, properties[key][agent], dict_properties)

    # Extract all states
    system_states = []
    for s in system:
        system_states.append(s)

    # A dictionary storing the states
    dict_state = state_map(system_states)
    dict_state2 = state_map2(system_states)
    actions = []
    for transition in transitions:
        for key in transition:
            act = transition[key][1]
            actions = actions + act
    actions = sorted(set(actions))  # sorted (not just set) so action numbering is reproducible across runs
    dict_actions = {}
    count_act = 1
    for act in actions:
        flag = True
        for key in dict_actions:
            if act == dict_actions[key]:
                flag = False
                break
        if flag:
            dict_actions.update({"action" + str(count_act): act})
            count_act = count_act + 1
    nonfinal_states = []
    for i in transitions:
        for key in i:
            T = map_transition(i[key], dict_state2, dict_actions)
            if T[0] not in nonfinal_states:
                nonfinal_states.append(T[0])

    final_states = [x for x in range(0, len(system)) if x not in nonfinal_states]

    final_state = state_search("S" + str(len(system) - 1), dict_state)
    # Generate the interface to Prism/Storm
    f = open("test1.pm", "w+")
    f.write("dtmc" + '\n' + '\n')
    f.write("module test" + '\n')
    f.write("  s: [0.." + str(len(system) - 1) + "]  init 0 ;" + '\n')
    # Initialize all properties based on their value in the initial state.
    initial = []
    for key in s_properties_normal['I']:
        initial = initial + s_properties_normal['I'][key]
    for i in dict_properties:
        f.write("  " + i + ":bool")  # +'  init false;\n')
        if i in initial:
            f.write('   init true;\n')
        else:
            f.write('   init false;\n')
    f.write("\n")
    for s in final_states:
        trans.update({'S' + str(s): [('S' + str(s), 1)]})
    for t in trans:

        if t == 'S2':
            MM = 1
        if len(trans[t]) == 1:
            f.write("     []")
            P1 = []
            for agent in s_properties_normal[t]:
                P1 = P1 + s_properties_normal[t][agent]
            current_s = state_search(t, dict_state)
            f.write('s=' + str(current_s))
            for key in dict_properties:
                if key in P1:
                    f.write('  &(' + key + '= true)  ')
                else:
                    f.write('  &(' + key + '= false)  ')

            P2 = []
            for agent in s_properties_normal[trans[t][0][0]]:
                P2 = P2 + s_properties_normal[trans[t][0][0]][agent]
            next_s = state_search(trans[t][0][0], dict_state)

            f.write("->" + "(s'=" + str(next_s) + ')')
            for key in dict_properties:
                if key in P2:
                    f.write('  &(' + key + '\'= true)  ')
                else:
                    f.write('  &(' + key + '\'= false)  ')
            f.write(';\n')
        else:

            f.write("     []")
            P1 = []
            for agent in s_properties_normal[t]:
                P1 = P1 + s_properties_normal[t][agent]

            current_s = state_search(t, dict_state)
            f.write('s=' + str(current_s))
            for key in dict_properties:
                if key in P1:
                    f.write('  &(' + key + '= true)  ')
                else:
                    f.write('  &(' + key + '= false)  ')

            P2 = []
            for agent in s_properties_normal[trans[t][0][0]]:
                P2 = P2 + s_properties_normal[trans[t][0][0]][agent]
            next_s = state_search(trans[t][0][0], dict_state)
            f.write("->" + str(trans[t][0][1]) + ": (s'=" + str(next_s) + ')')
            for key in dict_properties:
                if key in P2:
                    f.write('  &(' + key + '\'= true)  ')
                else:
                    f.write('  &(' + key + '\'= false)  ')
            next_states = trans[t][1:]
            for (s, p) in next_states:
                P2 = []
                for agent in s_properties_normal[s]:
                    P2 = P2 + s_properties_normal[s][agent]
                next_s = state_search(s, dict_state)
                f.write(" + " + str(p) + ": (s'=" + str(next_s) + ')')
                for key in dict_properties:
                    if key in P2:
                        f.write('  &(' + key + '\'= true)  ')
                    else:
                        f.write('  &(' + key + '\'= false)  ')
            f.write(";\n")
    f.write("\n\n endmodule")

    f.close()
    f = open("Specifications"+filenumber+".txt", "w+")
    f.write("The states are:\n")
    for key in dict_state2:
        f.write(str(key) + ": " + dict_state2[key] + '\n')
    f.write("The actions are:\n")
    for key in dict_actions:
        f.write(key + ": " + ''.join(dict_actions[key]) + '\n')
    f.write("The properties are:\n")

    for key in dict_properties:
        f.write(key + ": " + ''.join(dict_properties[key]) + '\n')

    f.close()

    return


def property_file_generation(final_states, properties,safety_properties, Fatal_Error_Messgaes, error_properties):
    N, safety_symbol_properties, fatal_properties, error_properties = property_processing(properties, safety_properties,
                                                                                          Fatal_Error_Messgaes,
                                                                                          error_properties)
    with open("PCTL.py", "w+") as f:
        f.write("import stormpy\n")
        f.write("import time\n")
        f.write("path = \"test1.pm\"\n")
        f.write("start = time.time()\n")
        f.write("prism_program = stormpy.parse_prism_program(path)\n")
        #f.write("mid = time.time()\n")
        #f.write("print(\"Time to parse the model: \", mid - start)\n")
        # Safety, consistent with the CTL encoding: G ( crashed | all-agents-safe ).
        # `crashed` is any error/fatal property; each agent must be safe or fatal, and
        # the per-agent conditions are joined with & (ALL agents safe). NOTE: the
        # previous encoding joined every agent after the first with |, i.e. it asked
        # for "at least one agent safe" (P=? [G ((a1)|(a2)|(a3))]) — a much weaker
        # property that did not match the CTL/AG safety.
        f.write("formula_str_1 = \"P=? [G ((")
        for p in error_properties:
            f.write(p + " | ")
        f.write("false) | (true")
        for agent in safety_symbol_properties:
            f.write(" & ((")
            for p in safety_symbol_properties[agent]:
                f.write(p + " & ")
            f.write("true )")
            for p in fatal_properties.get(agent, []):  # agent may never reach a fatal state
                f.write(" | " + p)
            f.write(")")
        f.write("))]\"\n")
        f.write("properties_1 = stormpy.parse_properties(formula_str_1, prism_program)\n")
        f.write("model_1 = stormpy.build_model(prism_program, properties_1)\n")
        f.write("result_1 = stormpy.model_checking(model_1, properties_1[0])\n")
        f.write("initial_state_1 = model_1.initial_states[0]\n")
        f.write('print(formula_str_1,\'=\',result_1.at(initial_state_1))\n')

        f.write("formula_str_2 = \"P=? [(")
        for p in error_properties:
            f.write("!" + p + " & ")
        f.write("true) U (")
        for p in error_properties:
            f.write("!" + p + " & ")
        f.write("true & (")
        first_state = True
        for state in final_states:
            for key in state:
                if first_state:
                    first_state = False
                else:
                    f.write(" | ")
                f.write("s= " + key[1:])
        f.write("))]\"\n")
        f.write("properties_2 = stormpy.parse_properties(formula_str_2, prism_program)\n")
        f.write("model_2 = stormpy.build_model(prism_program, properties_2)\n")
        f.write("result_2 = stormpy.model_checking(model_2, properties_2[0])\n")
        f.write("initial_state_2 = model_2.initial_states[0]\n")
        f.write("print(formula_str_2,\'=\',result_2.at(initial_state_2))\n")
        f.write("end = time.time()\n")
        f.write("print(f\"The time for PCTL model checking is: {end - start:.3f} seconds\")\n")

    return
