import os


#For a property P, find its key in the dictionary storing properties.
# Reverse lookup on dict_properties (symbol -> (agent, p)): build a reverse index
# once per dict instead of scanning it for every property. setdefault keeps the
# first matching symbol, matching the original left-to-right scan.
_symbol_rev_cache = {}


def symbol_property(agent,P,dict_properties):
    # dict_properties is append-only but may still be growing while this is called
    # (NuSMV builds and queries it in the same loop), so key the cache on (identity,
    # length) and rebuild the reverse index when the dict has grown.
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


def property_state_generation(s_properties_normal):
    property_state={}
    for state in s_properties_normal:
        for agent in s_properties_normal[state]:
            for p in s_properties_normal[state][agent]:
                if p not in property_state.keys():
                    property_state.update({p:[state]})
                else:
                    property_state[p].append(state)
    return property_state

def interface_generation(system, transitions, properties,safety_properties,Fatal_Error_Messgaes,final_states,error_properties):
    N, safety_symbol_properties,fatal_properties, error_properties =property_processing(properties,safety_properties,Fatal_Error_Messgaes, error_properties)
    property_state=property_state_generation(N)
    f = open("test1.smv", "w+")
    f.write("MODULE main" + '\n')
    f.write("VAR" + '\n')
    state = "   state : {" + ", ".join(system) + "};\n"
    f.write(state)
    f.write("ASSIGN\n")
    f.write("   init(state) := I;\n\n")
    f.write("   next(state) := case\n")
    next_state_dict={}
    for t in transitions:
        for key in t:
            cur=t[key][0]
            next=t[key][-1]
            if cur not in next_state_dict.keys():
                next_state_dict.update({cur:[next]})
            else:
                next_state_dict[cur].append(next)
    for cur in next_state_dict:
        next=next_state_dict[cur]
        f.write("      state = " + cur + " : {" + ", ".join(next) + "};\n")
    f.write("      TRUE :state;\n")
    f.write("   esac;\n")
    f.write("DEFINE\n")
    for p in property_state:
        f.write("   " + p + " := ")
        for state in property_state[p]:
            f.write("state = " + state + " | ")
        f.write("FALSE;\n")
    # Build the global safety condition once: for every agent, either all of its
    # safety properties hold, or the agent is in a fatal state.
    agent_conds = []
    for agent in safety_symbol_properties:
        cond = "(" + "".join(p + " & " for p in safety_symbol_properties[agent]) + "TRUE)"
        for p in fatal_properties.get(agent, []):  # agent may never reach a fatal state
            cond += " | " + p
        agent_conds.append("(" + cond + ")")
    safety_condition = " & ".join(agent_conds + ["TRUE"])
    # A state is "crashed" if any error/fatal property holds. The System-Crashed
    # state keeps only the crashing agent, so the other agents' (safe | fatal)
    # sub-conditions are vacuously false there; the system has halted, so safety is
    # not required. We therefore verify "not crashed -> safe", i.e. crashed | safety
    # (safety holds in every reachable state until the system crashes).
    crashed = "(" + " | ".join(list(error_properties) + ["FALSE"]) + ")"
    safe_unless_crashed = crashed + " | (" + safety_condition + ")"

    f.write("--CTL Properties\n")
    # Global safety, excluding crashed states. NOTE: the previous encoding wrote
    # `AG TRUE & <cond>`, which parses as `(AG TRUE) & <cond>` and only checked
    # <cond> in the initial state; this checks it in every non-crashed state.
    f.write("CTLSPEC AG (" + safe_unless_crashed + ")\n")
    # Same property as an invariant so nuXmv can verify it with IC3
    # (check_invar_ic3), which scales better than BDD-based CTL on large models.
    f.write("INVARSPEC " + safe_unless_crashed + "\n")
    # Liveness / no-deadlock: from EVERY reachable non-error state a final state is
    # reachable. This must be AG (all states); the previous EG only asserted the
    # existence of one such path and could not detect a state that cannot progress.
    f.write("CTLSPEC AG ((")
    for p in error_properties:
        f.write("!"+p + " & ")
    f.write("TRUE) -> EF (")
    for state in final_states:
        for key in state:
            f.write("state = " + key + " | ")
    f.write("FALSE))\n")
    f.close()
    # Also emit the nuXmv command script alongside the model (absolute paths so it
    # runs regardless of the working directory), used by SMVVerify to drive IC3.
    command_script_generation(os.path.abspath("test1.smv"),
                              os.path.abspath("nuxmv_commands.cmd"))
    return


def command_script_generation(smv_path, cmd_path="nuxmv_commands.cmd"):
    """Write a nuXmv command script that checks the model's CTL specifications with
    the BDD engine and its invariants (INVARSPEC) with IC3.

    Run it with:  nuXmv -source <cmd_path>
    IC3 (check_invar_ic3) proves/refutes the global safety invariant without
    building the full BDD state space, which scales to much larger models than
    BDD-based CTL model checking.
    """
    with open(cmd_path, "w+") as f:
        f.write("set on_failure_script_quits 1\n")   # abort the script on any error
        f.write('read_model -i "' + smv_path + '"\n')  # quote: the project path may contain spaces
        f.write("go\n")                               # flatten + encode + build BDD model
        f.write("check_ctlspec\n")                    # CTL properties via BDD
        f.write("build_boolean_model\n")
        f.write("check_invar_ic3\n")                  # INVARSPEC invariants via IC3
        f.write("quit\n")
    return cmd_path
