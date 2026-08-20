import copy
import time

# Fast deep-copy for the plain data structures used throughout this module
# (nested dict / list / tuple with immutable leaves, no reference cycles).
# Produces a fully independent copy identical in value to copy.deepcopy, but
# without deepcopy's memo/_keep_alive bookkeeping. Any unrecognised type falls
# back to the standard library, so it is always correct.
_std_deepcopy = copy.deepcopy


def _fast_deepcopy(obj):
    t = type(obj)
    # str leaves are inlined in the comprehensions below (they are the most common
    # leaf: predicate names and argument values), avoiding a recursive call each.
    if t is dict:
        return {k: (v if type(v) is str else _fast_deepcopy(v)) for k, v in obj.items()}
    if t is list:
        return [v if type(v) is str else _fast_deepcopy(v) for v in obj]
    if t is tuple:
        return tuple(v if type(v) is str else _fast_deepcopy(v) for v in obj)
    if t is str or t is int or t is float or t is bool or t is bytes \
            or obj is None or t is frozenset:
        return obj
    return _std_deepcopy(obj)


# --- Memoization for state-independent logical instantiation ---------------
# Rule instantiation depends only on constant inputs (knowledge base / action
# specification + domain + constants) but was recomputed for every state, doing
# a large amount of redundant deep-copying. These functions are pure, so we
# cache their result by argument *content* and hand back an independent deep
# copy on every call. Callers therefore observe exactly the same behaviour as
# before (they always received a fresh structure), only far fewer times.
_MISS = object()
_MEMO_REGISTRY = []


def _memoize_pure(func):
    cache = {}
    tokens = {}          # id(arg) -> (arg, repr(arg)); keeps args alive so ids

    def tok(o):          # are not reused, and repr is computed once per object
        e = tokens.get(id(o))
        if e is not None and e[0] is o:
            return e[1]
        r = repr(o)
        tokens[id(o)] = (o, r)
        return r

    def wrapper(*args):
        key = tuple(tok(a) for a in args)
        hit = cache.get(key, _MISS)
        if hit is _MISS:
            hit = func(*args)
            cache[key] = hit
        return _fast_deepcopy(hit)

    wrapper.__name__ = getattr(func, "__name__", "memoized")
    wrapper._clear = lambda: (cache.clear(), tokens.clear())
    _MEMO_REGISTRY.append(wrapper)
    return wrapper


def _clear_memoization_caches():
    for w in _MEMO_REGISTRY:
        w._clear()


# --- O(1) state deduplication index ----------------------------------------
# The generator repeatedly asked "does an equal state already exist?" with a
# linear `for k in system: if equal_state(...)` scan -> O(n^2) over the whole
# state space. _STATE_INDEX maps a canonical, label-independent key to the
# FIRST-inserted label of each distinct state, giving O(1) lookup. The key
# mirrors equal_state semantics exactly: same agent set, beliefs compared as a
# multiset (matching equal_substate), goals compared in order. setdefault keeps
# the first label, so lookups return the same match a linear scan would -> the
# generated state numbering is unchanged.
_STATE_INDEX = {}


def _canon_state(state):
    return tuple(sorted(
        (name,
         tuple(sorted(repr(b) for b in state[name][0])),
         tuple(repr(g) for g in state[name][1]))
        for name in state
    ))


def _index_state(label, state):
    _STATE_INDEX.setdefault(_canon_state(state), label)


def _find_equal_state(state):
    """Return the label of an already-seen state equal to `state`, or None."""
    return _STATE_INDEX.get(_canon_state(state))


keywords = ["forall", "exists", "not", "and", "implies", "or", "pre", "post", "a-goal", "=", "bel",
            "goal", "allgoals", "True", "False", "send:", "send!", "send?", "sent:", "sent!", "sent?","adopt", "drop", "insert", "delete", "allother",
            "all","insert"]
Event_Keywords=["adopt", "drop", "insert", "delete"]
Communication_Keywords=["send:", "send!", "send?", "sent:", "sent!", "sent?"]
symbols = ["(", ")", ".", ",", "[", "]", "|"]

class Agent:
    def __init__(self, name, belief_base, goals):
        self.name = name
        self.belief_base = belief_base
        self.goals = goals
        self.last_beliefs=[]
        self.decision_needed=False
        self.sent_messages = []
        self.received_messages = []
        self.desired_next_state = []

# Retrieve all information from the predicate, the input predicate is contained in a string,
# the output of all information of the predicate are stored in a standard form.
def predicate_information(predicate,constants):
    information = {"name": "", "list_contain": "", "values_in_list": [[], []], "values_in_non_list": [],
                   "variables": []}
    i = 0
    flag = 0
    empty = True
    evaluated = False
    name = ""
    nested = False
    while i < len(predicate):
        if flag == 0 and predicate[i] != '(':
            information["name"] = information["name"] + predicate[i]
        elif flag == 0 and predicate[i] == '(':
            flag = 1
        elif flag == 1 and predicate[i] == '[':
            information["list_contain"] = True
            flag = 2
        elif flag == 1 and predicate[i] != '[':
            information["list_contain"] = False
            name = name + predicate[i]
            flag = 3
        # Store list value in two sublist, need one more flag to store if the second list is empty.
        elif flag == 2 and empty:
            if predicate[i] != ',' and predicate[i] != '|' and predicate[i] != ']':
                name = name + predicate[i]
            elif predicate[i] == '|':
                empty = False
                information["values_in_list"][0].append(name)
                if name not in constants:
                    information["variables"].append(name)
                name = ""
            else:
                information["values_in_list"][0].append(name)
                if name not in constants:
                    information["variables"].append(name)
                name = ""
        elif flag == 2 and not empty:
            if not nested and not evaluated:
                evaluated = True
                if predicate[i] != '[':
                    nested = True
            if not nested:
                if predicate[i] != ',' and predicate[i] != '[' and predicate[i] != ']':
                    name = name + predicate[i]
                elif predicate[i] == ',' or predicate[i] == ']':
                    if name != "":
                        information["values_in_list"][1].append(name)
                        if name not in constants:
                            information["variables"].append(name)
                        name = ""
            elif evaluated and nested:
                if predicate[i] != ']':
                    name = name + predicate[i]
                else:
                    information["values_in_list"][1] = name
                    information["variables"].append(name)
        elif flag == 3:
            if predicate[i] != ',' and predicate[i] != ')':
                name = name + predicate[i]
            elif predicate[i] == ',' or predicate[i] == ')':
                if name != "":
                    information["values_in_non_list"].append(name)
                    if name not in constants:
                        information["variables"].append(name)
                    name = ""
        i = i + 1
    return information

# Process a rule of the inputs
def input_process(rule,constants):
    standard_form = []
    for predicate in rule:
        if predicate in keywords:
            standard_form.append(predicate)
        else:
            standard_form.append(predicate_information(predicate,constants))
    return standard_form

#Process a belief base
def process_beliefs(beliefs,constants):
    processed = []
    for i in beliefs:
        processed.append(predicate_information(i,constants))
    return processed

#Process a goal base
def process_belief_list(belief_list,constants):
    processed = []
    for i in belief_list:
        processed.append(process_beliefs(i,constants))
    return processed

# Transform a predicate to a readble form
def transform_to_normalform(predicate_information):
    predicate = predicate_information['name']
    if predicate_information['values_in_list'] == [[], []] and predicate_information['values_in_non_list'] == [] and \
            predicate_information["variables"] == []:
        return predicate
    if predicate_information['list_contain']:
        predicate = predicate + "(["
        pr = predicate_information['values_in_list'][0]
        i = 0
        while i < len(pr):
            predicate = predicate + pr[i]
            if i < len(pr) - 1:
                predicate = predicate + ','
            else:
                predicate = predicate + '])'
            i = i + 1
    else:
        predicate = predicate + "("
        pr = predicate_information['values_in_non_list']
        i = 0
        while i < len(pr):
            predicate = predicate + pr[i]
            if i < len(pr) - 1:
                predicate = predicate + ','
            else:
                predicate = predicate + ')'
            i = i + 1
    return predicate

# Transform a state list to the readable form
def state_normal_representation(state):
    normal = []
    for item in state:
        normal.append(transform_to_normalform(item))
    return normal

#Transform a state list to the readable form
def state_list_normal_representation(states):
    reformed = []
    for state in states:
        reformed.append(state_normal_representation(state))
    return reformed

def system_goals_normal_representation(system_goals):
    goals_rep = {}
    for key in system_goals:
        goals_rep.update({key: state_list_normal_representation(system_goals[key])})
    return goals_rep

#Transform a system state to the readable form
def system_state_normal_representation(system_state):
    reformed = {}
    for key in system_state:
        B = system_state[key][0]
        G = system_state[key][1]
        B2 = state_normal_representation(B)
        G2 = state_list_normal_representation(G)
        reformed.update({key: (B2, G2)})
    return reformed

#Transform multiple system state to the readable form
def transform_multi_states_normal(multi_state):
    reformed=[]
    for key in multi_state:
        B=state_normal_representation(multi_state[key][0])
        G=state_list_normal_representation(multi_state[key][1])
        D={key:(B,G)}
        reformed.append(D)
    return reformed

#Transform a mental state to the readable form.
def transform_mental_states_normal(mental_state):
    B=state_normal_representation(mental_state[0])
    G=state_list_normal_representation(mental_state[1])
    return (B,G)

# Transform a rule to the readable form
def rule_normal_representation(rule, constants):
    normal = ""
    for item in rule:
        if type(item) == type(True):
            item = str(item)
        if (item in keywords and item not in Event_Keywords) or item in constants:
            normal = normal + str(item) + " "
        elif item in Event_Keywords:
            normal=normal+str(item)+ "-"
        elif item['name'] in Communication_Keywords:
            normal = normal + transform_to_normalform(item)  + "-"
        else:
            normal = normal + transform_to_normalform(item) + " "
    return normal

def rules_normal_representation(rules,constants):
    R=[]
    for r in rules:
        R.append(rule_normal_representation(r,constants))
    return R

#Test if a system state is a final state
def test_final_state(state):
    for key in state:
        for key2 in state[key]:
            if state[key][key2][1] != []:
                return False
    return True

# Find the all occurrence positions of the keyword in the list, return a list either contain all occurrence of the keyword in the list.
def find_position_in_list(L, keyword):
    i = 0
    store = []
    while i < len(L):
        if L[i] == keyword:
            store.append(i)
        i = i + 1
    return store

# Evaluate if the given variable occurs at the both side of the implication rule
def variable_implication_both_side(rule, var):
    left = False
    right = False
    for predicate in rule[0:find_position_in_list(rule, "implies")[0]]:
        if predicate not in keywords:
            if var in predicate["variables"]:
                left = True
    for predicate in rule[find_position_in_list(rule, "implies")[0] + 1:]:
        if predicate not in keywords:
            if var in predicate["variables"]:
                right = True
    return left and right

# Remove single universal variables only occuring at the one side of implication
def instantiate_universal_variable_implication_single(rule, var, domain):
    previous_symbol_not = False
    instantiated_rule = []
    not_add = False
    for predicate in rule:
        if predicate not in keywords:
            if var in predicate["variables"]:
                for value in domain:
                    if previous_symbol_not and not_add:
                        instantiated_rule.append("not")
                    predicate_copy = _fast_deepcopy(predicate)
                    if predicate_copy["list_contain"]:
                        i = 0
                        while i < len(predicate_copy["values_in_list"][0]):
                            if predicate_copy["values_in_list"][0][i] == var:
                                predicate_copy["values_in_list"][0][i] = value
                                predicate_copy["variables"].remove(var)
                            i = i + 1
                    else:
                        i = 0
                        while i < len(predicate_copy["values_in_non_list"]):
                            if predicate_copy["values_in_non_list"][i] == var:
                                predicate_copy["values_in_non_list"][i] = value
                                predicate_copy["variables"].remove(var)
                            i = i + 1
                    instantiated_rule.append(predicate_copy)
                    instantiated_rule.append("and")
                    not_add = True
            else:
                instantiated_rule.append(predicate)
            if instantiated_rule[-1] == "and":
                instantiated_rule = instantiated_rule[:-1]
            previous_symbol_not = False
        else:
            instantiated_rule.append(predicate)
            if predicate == "not":
                previous_symbol_not = True
            else:
                previous_symbol_not = False
    return instantiated_rule

# Remove all universal variables and remove all quantified parts.
@_memoize_pure
def universal_variable_instantiation(L, domain,constants):
    """Part of Ground(R): expand a rule's universally quantified variables.

    A variable declared `forall x in D` is instantiated over every value of the
    domain D, turning one quantified rule into its finite set of ground instances
    (rule form ∀x.(φ(x) → ψ(x)), Def. 6). Variables that do not range over a
    domain are left for existential binding against the model at derivation time.
    Memoized: the result depends only on (rule, domain, constants).
    """
    universal_vars = []
    positions = find_position_in_list(L, 'in')
    var_domain = {}
    for pos in positions:
        var_domain.update({L[pos - 1][-1]: L[pos + 1]})
    if positions != []:
        new_L = []
        i = 0
        while i < len(positions):
            if i == 0:
                new_L = new_L + L[0:positions[i]]
                S = new_L[-1]
                S = S + L[positions[i] + 2]
                new_L[-1] = S
            else:
                new_L = new_L + L[positions[i - 1] + 3:positions[i]]
                S = new_L[-1] + L[positions[i] + 2]
                new_L[-1] = S
            i = i + 1
        new_L = new_L + L[positions[-1] + 3:]
        L = new_L
    if L[0] == "forall":
        for i in L[1]:
            if i != "," and i != ".":
                universal_vars.append(i)
        L = L[2:]
    if L[0] == "exists":
        L = L[2:]
    universal_var_single = []
    universal_var_both = []
    rule = input_process(L,constants)
    for var in universal_vars:
        if variable_implication_both_side(rule, var):
            universal_var_both.append(var)
        else:
            universal_var_single.append(var)
    rules = []
    rules_copy = [_fast_deepcopy(rule)]

    if universal_var_single != []:
        for new_rule in rules_copy:
            temp = new_rule

            for var in universal_var_single:
                temp = instantiate_universal_variable_implication_single(temp, var, domain[var_domain[var]])
            rules.append(temp)

        rules = [x for x in rules if x not in rules_copy]
    if universal_var_single == []:
        rules.append(rule)
    return rules

#Separate rules into fully instatiated rules and partial instantiated rules
def separate_rules(L, domain,constants):
    universal_instantiated_rules = []
    for rule in L:
        processed_rules=universal_variable_instantiation(rule, domain,constants)
        for i in processed_rules:  # already an independent copy from the memoized call
            universal_instantiated_rules.append(i)
    fully_instantiated_rules = []
    partial_instantiated_rules = []
    for rule in universal_instantiated_rules:
        fully_instantiated = True
        r = 0
        while r < len(rule) and fully_instantiated:
            if rule[r] not in keywords:
                if rule[r]["variables"] != []:
                    fully_instantiated = False
            r = r + 1
        if fully_instantiated:
            fully_instantiated_rules.append(rule)
        partial_instantiated_rules = [x for x in universal_instantiated_rules if x not in fully_instantiated_rules]
    return (fully_instantiated_rules, partial_instantiated_rules)

@_memoize_pure
def instantiate_rules(L, domain,constants):
    universal_instantiated_rules = []
    for rule in L:
        processed_rules=universal_variable_instantiation(rule, domain,constants)
        for i in processed_rules:  # already an independent copy from the memoized call
            universal_instantiated_rules.append(i)
    return universal_instantiated_rules

# Extract all predicates' name of a rule
def predicate_in_rules(rule):
    predicate_names = []
    for predicate in rule:
        if predicate not in keywords:
            if predicate["name"] not in predicate_names:
                predicate_names.append(predicate["name"])
    return predicate_names

# Return the position of a predicate occuring in the rule: use to evaluate if a predicate
# occurs both of the implication.
def predicate_position_implies(predicate_name, rule):
    i = 0
    place = "Unknown"
    while i < len(rule) and place != "right":
        if rule[i] not in keywords:
            if rule[i]["name"] == predicate_name:
                if 'implies' in rule[i + 1:]:
                    place = "Left"
                elif 'implies' in rule[:i] and place != "Left":
                    place = "Right"
                elif 'implies' in rule[:i]:
                    place = "Both"
        i = i + 1
    return place

# For a set of predicates and rules, return a pair containing the position information of each predicate
def predicates_position_in_rules(predicates, rules):
    predicates_position = []
    for i in predicates:
        j = 0
        flag = True
        position = "Unknown"
        while j < len(rules) and flag:
            if position == "Unknown":
                position = predicate_position_implies(i, rules[j])
            elif position == "Left":
                if predicate_position_implies(i, rules[j]) == "Right" or predicate_position_implies(i,
                                                                                                    rules[j]) == "Both":
                    position = "Both"
                    flag = False
            elif position == "Right":
                if predicate_position_implies(i, rules[j]) == "Left" or predicate_position_implies(i,
                                                                                                   rules[j]) == "Both":
                    position = "Both"
                    flag = False
            j = j + 1
        predicates_position.append((i, position))
    return predicates_position

# In a rule, evaluate if all predicates occuring at the leftside belong to the give predicates set.
# This function is usually used to evaluates if the rule should be instantiated at first.
# If all predicates occuring at the leftside only occur at the leftside of all processed rules, then we process the rule at first.
def predicate_in_left_rule(predicates, rule):
    answer = True
    i = 0
    pos = find_position_in_list(rule, 'implies')[0]
    existing_predicates = predicate_in_rules(rule[0:pos])
    while i < len(existing_predicates) and answer:
        if existing_predicates[i] not in predicates:
            answer = False
        i = i + 1
    return answer

# Find suitable substitution
def predicate_existential_variables_instantiation(atoms, predicate, constants):
    substitution = []
    sub_temp = []
    atoms = [atom for atom in atoms if atom["name"] == predicate["name"]]
    if not predicate["list_contain"]:
        predicate_copy = _fast_deepcopy(predicate)
        for atom in atoms:
            flag = True
            for var in predicate["variables"]:
                i = 0
                while i < len(predicate_copy["values_in_non_list"]) and flag:
                    if predicate_copy["values_in_non_list"][i] in constants:
                        if atom["values_in_non_list"][i] != predicate_copy["values_in_non_list"][i]:
                            flag = False
                    else:
                        if predicate_copy["values_in_non_list"][i] == var:
                            predicate_copy["values_in_non_list"][i] = atom["values_in_non_list"][i]
                            sub_temp.append((var, atom["values_in_non_list"][i]))
                    i = i + 1
            if sub_temp != []:
                substitution.append(sub_temp)
                sub_temp = []
            predicate_copy = _fast_deepcopy(predicate)
    else:
        predicate_copy = _fast_deepcopy(predicate)
        for atom in atoms:
            flag = True
            if predicate_copy["values_in_list"][1] == [] and len(predicate_copy["values_in_list"][0]) == len(
                    atom["values_in_list"][0]):
                for var in predicate["variables"]:
                    i = 0
                    while i < len(predicate_copy["values_in_list"][0]) and flag:
                        if predicate_copy["values_in_list"][0][i] in constants:
                            if atom["values_in_list"][0][i] != predicate_copy["values_in_list"][0][i]:
                                flag = False
                        else:
                            if predicate_copy["values_in_list"][0][i] == var:
                                predicate_copy["values_in_list"][0][i] = atom["values_in_list"][0][i]
                                sub_temp.append((var, atom["values_in_list"][0][i]))
                        i = i + 1
                if sub_temp != []:
                    substitution.append(sub_temp)
                    sub_temp = []
                predicate_copy = _fast_deepcopy(predicate)
            else:
                if len(predicate_copy["values_in_list"][0]) <= len(atom["values_in_list"][0]) and \
                        predicate_copy["values_in_list"][1] != []:
                    subtract = len(predicate_copy["values_in_list"][0]) - len(atom["values_in_list"][0])
                    list_var = predicate_copy["values_in_list"][1]
                    if len(predicate_copy["values_in_list"][0]) == len(atom["values_in_list"][0]):
                        sub_temp.append((list_var, []))
                    else:
                        second_list = atom["values_in_list"][0][subtract:]
                        sub_temp.append((list_var, second_list))

                    for var in predicate["variables"]:
                        i = 0
                        while i < len(predicate_copy["values_in_list"][0]) and flag:
                            if predicate_copy["values_in_list"][0][i] in constants:
                                if atom["values_in_list"][0][i] != predicate_copy["values_in_list"][0][i]:
                                    flag = False
                            else:
                                if predicate_copy["values_in_list"][0][i] == var:
                                    predicate_copy["values_in_list"][0][i] = atom["values_in_list"][0][i]
                                    sub_temp.append((var, atom["values_in_list"][0][i]))
                            i = i + 1
                    if flag:
                        predicate_copy["variables"].remove(list_var)
                        if sub_temp != []:
                            substitution.append(sub_temp)

                    predicate_copy = _fast_deepcopy(predicate)
                    sub_temp = []
    return substitution

#Substitute a predicate with a substitution list.
def substitute_predicate(predicate, substitution):
    for sub in substitution:
        if sub[0] in predicate["variables"]:
            if predicate["list_contain"]:
                if predicate["values_in_list"][1] == sub[0]:
                    predicate["values_in_list"][1] = sub[1]
                    if sub[1] != []:
                        predicate["values_in_list"][0].extend(sub[1])
                        predicate["values_in_list"][1] = []
                else:
                    count = 0
                    while count < len(predicate["values_in_list"][0]):
                        if predicate["values_in_list"][0][count] == sub[0]:
                            predicate["values_in_list"][0][count] = sub[1]
                        count = count + 1
            else:
                count = 0
                while count < len(predicate["values_in_non_list"]):
                    if predicate["values_in_non_list"][count] == sub[0]:
                        predicate["values_in_non_list"][count] = sub[1]
                    count = count + 1
            predicate["variables"].remove(sub[0])
    return predicate

# instantiate the rule contianing variables to fully instantiated rules
def existential_variable_rule_instantiation(existential_rule, atoms, constants):
    instantiated_rules = []
    instantiated_rules.append(existential_rule)
    i = 0
    while i < len(instantiated_rules):
        rule = instantiated_rules[i]  # read-only here; rule_store below is the mutated working copy
        count = 0
        flag = True
        temp = []
        while count < len(rule) and flag:
            predicate = rule[count]
            if predicate not in keywords:
                if predicate["variables"] != []:
                    substitution = predicate_existential_variables_instantiation(atoms, predicate, constants)
                    if substitution != []:
                        flag = False
                        for sub in substitution:
                            rule_store = _fast_deepcopy(rule)
                            temp = rule_store[:count]
                            for predicate in rule_store[count:]:
                                if predicate not in keywords:
                                    predicate_update = substitute_predicate(predicate, sub)
                                    temp.append(predicate_update)
                                else:
                                    temp.append(predicate)
                            instantiated_rules.append(temp)
                        instantiated_rules = [x for x in instantiated_rules if x != rule]
                else:
                    temp.append(predicate)
            else:
                temp.append(predicate)
            count = count + 1
        if flag:
            i = i + 1
    return instantiated_rules


# ===========================================================================
# Correspondence to the vGOAL formal semantics (JAAMAS paper)
# ---------------------------------------------------------------------------
# A rule set is an *inductive definition* R of rules  B_1 ∧ ... ∧ B_n → A
# (Definition 1), interpreted under *least-fixpoint* semantics (Definition 2).
# Given a parameter interpretation A (the fixed inputs A_0 — here the agent's
# belief base plus a-goal atoms), the immediate-consequence operator is
#
#     F_{R,A}(M) = A ∪ { A_head | (B_1 ∧ ... ∧ B_n → A_head) ∈ R,
#                                  and B_1,...,B_n are satisfied in M ∪ A }
#
# and the least fixpoint LFP(R, A) is the limit of  M_0 = ∅,  M_{i+1} = F(M_i).
#
# Code ↔ theory map:
#   least_fixpoint(...)            = LFP(R, A)          (Definition 2)
#   _immediate_consequence(...)    = one application of F_{R,A}
#   pattern_match_at_left_rule    = "B_1,...,B_n satisfied in M" (the body test)
#   derivation_at_right_rule       = the { A_head | ... } set-builder (the head)
#   state_property_generation(...) = P = LFP(Ground(Knowledge), A_0)  (Eq. 1 / Def. 8)
#   universal_/existential_variable_instantiation, separate_rules,
#   instantiate_rules               = Ground(R), the finite grounding over domain D
#
# Staged reasoning cycle (Section 3.3), each stage a New(R, A) = LFP(R, A) \ A:
#   Knowledge  P = New(Ground(Knowledge), A_0)            state_property_generation
#   Decisions  D = New(Ground(Decisions), A_0∪P)          action_constraints_analysis
#   Outcomes   O = New(Ground(Outcomes),  A_0∪P∪D)        action_enableness_analysis
#   Sent       S = New(Ground(Sent),      A_0∪P∪D)        communication_analysis
#   Events     R = New(Ground(Events),    A_0∪P∪M^r)      event_analysis
# (In system_generation the Decisions/Outcomes/Effects rule sets arrive under the
#  legacy parameter names constraints_of_action_generation / enableness_of_actions
#  / action_specification respectively.)
# ===========================================================================


# Body test of the operator F_{R,A}: decide whether the rule body B_1 ∧ ... ∧ B_n
# is satisfied in the current model `atoms` (= M ∪ A). Each body literal is
# rewritten in place to True/False: a positive literal is True iff its atom is in
# `atoms`; a literal guarded by 'not' encodes a negated (parameter) literal.
def pattern_match_at_left_rule(rule, atoms):
    pos = find_position_in_list(rule, 'implies')[0]
    i = 0
    flag = True
    while i < pos and flag:
        if rule[i] not in keywords:
            if rule[i] in atoms or rule[i] == True:
                rule[i] = True
                if i > 0 and rule[i - 1] == 'not':
                    flag = False
            else:
                rule[i] = False
                if i > 0 and rule[i - 1] != 'not':
                    flag = False
        i = i + 1
    return rule

# Head of the operator F_{R,A}: once the body has been evaluated by
# pattern_match_at_left_rule, yield the derived head atom A iff every body
# literal is satisfied (True, or False under 'not'); otherwise yield nothing.
# This realises the "{ A_head | body satisfied }" set-builder of F_{R,A}(M).
def derivation_at_right_rule(rule):
    generated_atoms = []
    flag = True
    i = 0
    pos = find_position_in_list(rule, 'implies')[0]
    while i < pos and flag:
        if rule[i] not in keywords:
            if rule[i] != True and (i == 0 or rule[i - 1] != 'not'):
                flag = False
            elif rule[i] == True and (i > 0 and rule[i - 1] == 'not'):
                flag = False
        i = i + 1
    if flag:
        generated_atoms = rule[pos + 1:]
        # generated_atoms = [x for x in generated_atoms if x not in keywords]
    return generated_atoms

def _immediate_consequence(atoms, rules_to_fire, fully_instantiated, constants):
    """One application of the immediate-consequence operator F_{R,A} (Definition 2).

    Given the current model `atoms` (= M ∪ A) and the rules to try, return
    ``(atoms', newly_derived)`` where ``atoms'`` extends `atoms` with the head of
    every rule whose body is satisfied in `atoms`. `newly_derived` lists the rules
    that fired; it is empty exactly when `atoms` is already closed under
    `rules_to_fire`, i.e. a fixpoint has been reached for this rule set.

    All body tests are evaluated against the *same* model `atoms` (the value at
    entry), so this is the synchronous operator F(M), not a chained rewrite.
    """
    # Ground the rules against the current model: fully-instantiated rules are
    # taken as-is; the rest have their existential variables bound to `atoms`.
    expanded = []
    for rule in rules_to_fire:
        if rule in fully_instantiated:
            expanded.append(rule)
        else:
            expanded = expanded + existential_variable_rule_instantiation(rule, atoms, constants)
    # Only rules whose head is not already derived can contribute.
    candidates = [x for x in expanded if x[-1] not in atoms]
    # Evaluate every body against the frozen model, then collect the derivable heads.
    evaluated = [pattern_match_at_left_rule(rule, atoms) for rule in candidates]
    newly_derived = []
    for rule in evaluated:
        head = derivation_at_right_rule(rule)
        if head != [] and head[0] not in atoms:
            newly_derived.append(rule)
            atoms = atoms + head
    return atoms, newly_derived


def least_fixpoint(atoms, fully_instantiated, partial_instantiated, constants):
    """LFP(R, A) — least fixpoint of the inductive definition R (Definition 2).

    `atoms` is the running model M, initialised to the parameter interpretation A
    (the belief/prior-stage atoms, i.e. M_0 = A). The immediate-consequence
    operator F_{R,A} is applied repeatedly, M_{i+1} = F(M_i), until a pass derives
    no new atom — the least fixpoint. `fully_instantiated`/`partial_instantiated`
    are the ground rules R (partial ones still carry existential variables bound
    per application). Behaviourally identical to the former ``atoms_derivation``.
    """
    if fully_instantiated == [] and partial_instantiated == []:
        return atoms

    # Stratification (Section 2 / 3.2): predicates occurring only in rule bodies
    # are parameter (base) predicates. A rule whose body mentions only such
    # predicates belongs to stratum 0 — it can fire directly from A and needs to
    # be applied only once; the remaining (recursively defined) rules are then
    # iterated to the fixpoint.
    predicates = []
    for rule in fully_instantiated + partial_instantiated:
        predicates = predicates + predicate_in_rules(rule)
    predicates = list(set(predicates))
    predicates_at_left = []
    for i in predicates_position_in_rules(predicates, partial_instantiated + fully_instantiated):
        if i[1] == 'Left':
            predicates_at_left.append(i[0])

    stratum0 = []
    for rule in partial_instantiated + fully_instantiated:
        if predicate_in_left_rule(predicates_at_left, rule):
            stratum0.append(rule)
    partial_instantiated = [x for x in partial_instantiated if x not in stratum0]
    fully_instantiated = [x for x in fully_instantiated if x not in stratum0]

    # F applied once to the stratum-0 rules ...
    atoms, newly_derived = _immediate_consequence(atoms, stratum0, fully_instantiated, constants)
    # ... then iterate F over the recursive rules until the fixpoint (no new atom).
    while newly_derived != []:
        atoms, newly_derived = _immediate_consequence(
            atoms, partial_instantiated + fully_instantiated, fully_instantiated, constants)

    return atoms


# Backwards-compatible alias for the previous name.
atoms_derivation = least_fixpoint

# Derived property set of a substate: P = LFP(Ground(Knowledge), A_0), i.e. the
# least fixpoint of the Knowledge rule set over the parameter interpretation A_0
# (the belief base). This is Equation (1) / Definition 8 (Safe Substate): safety
# checking reduces to a set-inclusion test Safety ⊆ P over this fixpoint.
def state_property_generation(belief_base, knowledge_base, domain, constants):
    rules = []
    for i in knowledge_base:
        rules.append(i.split())
    for i in rules:
        if len(i) == 1:
            belief_base = belief_base + i
    rules = [x for x in rules if x[0] not in belief_base]
    # Ground(Knowledge): split the grounded Knowledge rules into the
    # fully-instantiated and partially-instantiated (existential) ground rules.
    fully_instantiated, partial_instantiated = separate_rules(rules, domain, constants)
    atoms_current = []
    for i in belief_base:
        if type(i) == type("1"):
            atoms_current.append(predicate_information(i, constants))
        else:
            atoms_current.append(i)
    # atoms_current is the parameter interpretation A_0 (the belief base as atoms);
    # least_fixpoint closes it under the Knowledge rules -> P = LFP(Knowledge, A_0).
    atoms = least_fixpoint(atoms_current, fully_instantiated, partial_instantiated, constants)
    return atoms

#Instantiate a rule with a set of substitutions.
def rule_partial_instantiation(rule, substitutions):
    instantiated_rules = []
    for sub in substitutions:
        r = _fast_deepcopy(rule)
        instantiated_rule = []
        for predicate in r:
            if predicate in keywords:
                instantiated_rule.append(predicate)
            else:
                instantiated_rule.append(substitute_predicate(predicate, sub))
        instantiated_rules.append(instantiated_rule)
    return instantiated_rules


#Evaluate if substates (i.e., agent states) are equal.
def equal_substate(state1, state2):
    flag = 0
    for i in state1:
        for j in state2:
            if i == j:
                flag = flag + 1
    if flag == len(state1) and flag==len(state2):
        return True
    else:
        return False


#Evaluate if a transition is included in the generated transitions.
def equal_transition(transitions, transition):
    flag=True
    for tr in transitions:
        for key in tr:
            if tr[key] == transition:
                flag = False
                break
    return flag

#Evaluate if a dictionary is empty.
def empty_dict(D):
    for key in D:
        if D[key]!=[]:
            return False
    return True

#Evaluate if the state properties is generated.
def exists_state_property(agent,state,state_properties_dict):
    for key in state_properties_dict:
        if agent in state_properties_dict[key].keys():
            state1 = state_properties_dict[key][agent][0][0]
            state2 = state[0]
            if equal_substate(state1, state2):
                return key
        else:
            return None
    return None

def generated_properties_evaluation(beliefs,belief_properties):
    beliefs_set = set(beliefs)          # invariant across the loop; was recomputed every iteration
    subset=None
    i=0
    for b in belief_properties['B']:
        b_set = set(b)
        if b_set==beliefs_set:
            return i
        elif b_set.issubset(beliefs_set):
            subset=-i-1
        i=i+1
    return subset

def properties_generation(belief_base, belief_properties,belief_properties_rep,knowledge_base,domain,constants,dummy_flag):
    """Knowledge stage with caching: return P = New(Ground(Knowledge), A_0) for a
    belief base, reusing a previously computed result when the same (or a subset)
    belief base has been seen before.

    `belief_properties` is a growing cache of (belief base -> derived properties)
    pairs; `generated_properties_evaluation` looks the current belief base up in
    it. On a miss the properties are derived from scratch via
    `state_property_generation` (the least fixpoint) and added to the cache.
    Returns (belief_properties, belief_properties_rep, atom_current, atom_current_rep).
    """
    belief_base_rep=state_normal_representation(belief_base)
    generated_P = generated_properties_evaluation(belief_base_rep, belief_properties_rep)

    if generated_P == None:
        belief_properties['B'].append(belief_base)
        belief_properties_rep['B'].append(belief_base_rep)

        atom_current = state_property_generation(belief_base, knowledge_base, domain, constants)
        belief_properties['P'].append(atom_current)
        belief_properties_rep['P'].append(state_normal_representation(atom_current))
    elif generated_P<0:
        belief_properties['B'].append(belief_base)
        belief_properties_rep['B'].append(belief_base_rep)
        N = -generated_P - 1
        B = [x for x in belief_base or belief_properties['P'][N]]
        atom_current = state_property_generation(B, knowledge_base, domain, constants)

        belief_properties['P'].append(atom_current)
        belief_properties_rep['P'].append(state_normal_representation(atom_current))
    else:
        atom_current = belief_properties['P'][generated_P]
    atom_current_rep = state_normal_representation(atom_current)
    return (belief_properties,belief_properties_rep,atom_current,atom_current_rep)

# Decisions stage (Section 3.3): D = New(Ground(Decisions), A_0 ∪ P), i.e. the
# enabled decisions newly derived by the Decisions rule set over the belief base
# and derived properties. New(R, A) = LFP(R, A) \ A; since decision rules are not
# recursive, one application of the operator F already yields the fixpoint.
# (Here `action_constraints` is the Decisions rule set; `atoms_current_state` is A.)
def action_constraints_analysis(action_constraints, atoms_current_state, atoms_goal_state, domain, constants):
    enabled_condition = []
    constraints = []
    All_Act_Cons_Name = []
    for constraint in action_constraints:
        constraints.append(constraint.split())
    instantiated_constraints=instantiate_rules(constraints,domain,constants)
    for constraint in instantiated_constraints:
        act_cons = constraint[-1]
        if act_cons['name'] not in All_Act_Cons_Name:
            All_Act_Cons_Name.append(act_cons['name'])
        fully_instantiated = existential_variable_rule_instantiation(constraint, atoms_current_state, constants)
        fully_instantiated_rep=rules_normal_representation(fully_instantiated,constants)
        for rule in fully_instantiated:
            new_rule = pattern_match_at_left_rule(rule, atoms_current_state)
            enabled = derivation_at_right_rule(new_rule)
            if enabled != []:
                enabled_condition.append(enabled)
    return (enabled_condition, All_Act_Cons_Name,fully_instantiated_rep)

def enabled_constraints_process(enabled_constraints, constants):
    enabled_constraints = sum(enabled_constraints, [])
    enabled_constraints_rep = state_normal_representation(enabled_constraints)
    enabled_constraints_rep = list(set(enabled_constraints_rep))
    enabled_constraints = []
    for i in enabled_constraints_rep:
        enabled_constraints.append(predicate_information(i, constants))
    return enabled_constraints

def action_enableness_analysis(action_enableness, atom_current_state, action_constraints, domain, All_Act_Cons_Name,constants):
    """Outcomes stage: O = New(Ground(Outcomes), A_0 ∪ P ∪ D). Grounds the
    Outcomes rules (`action_enableness`) and, over the current model plus the
    enabled decisions D (`action_constraints`), derives the outcome atoms each
    enabled decision may produce. When a fatal atom is present only the
    fatal-handling outcomes are kept. A decision mapping to several outcomes is
    the sole source of nondeterminism in the reasoning cycle.
    """
    Act_Cons_Name = []
    for i in action_constraints:
        Act_Cons_Name.append(i['name'])
    Act_Cons_Name = list(set(Act_Cons_Name))

    enabled_actions = []
    enableness_rule = []
    for enableness in action_enableness:
        enableness_rule.append(enableness.split())

    instantiated_constraints=instantiate_rules(enableness_rule,domain,constants)
    if predicate_information('fatal',constants) in atom_current_state:
        instantiated_constraints=[rule for rule in instantiated_constraints if (predicate_information('fatal',constants) in rule)]
    else:
        fatal_constraints=[rule for rule in instantiated_constraints if (predicate_information('fatal',constants) in rule)]
        instantiated_constraints=[rule for rule in instantiated_constraints if rule not in fatal_constraints]
    final_constraints = []
    for rule in instantiated_constraints:
        pos1 = find_position_in_list(rule, 'implies')[0]
        pos2 = find_position_in_list(rule, 'not')
        negative_predicates = []
        conclusion = rule[pos1 + 1]
        for pos in pos2:
            negative_predicates.append(rule[pos + 1])
        current_action_constraint = []
        flag_Act_Cons = True
        for predicate in rule[0:pos1]:
            if predicate not in keywords:
                if predicate["name"] in Act_Cons_Name:
                    current_action_constraint = predicate
                    break
                if predicate["name"] in All_Act_Cons_Name:
                    flag_Act_Cons = False
        if flag_Act_Cons:
            final_constraints.append(rule)
        if current_action_constraint != []:
            positive_predicates = [x for x in rule[0:pos1] if
                                   x not in negative_predicates and x != current_action_constraint and x not in keywords]
            operation_rule = []
            for predicate in positive_predicates:
                operation_rule.append(predicate)
                operation_rule.append("and")
            if negative_predicates != []:
                for predicate in negative_predicates:
                    operation_rule.append("not")
                    operation_rule.append(predicate)
                    operation_rule.append("and")
            operation_rule = operation_rule[:-1]
            operation_rule.append("implies")
            operation_rule.append(conclusion)
            if current_action_constraint in action_constraints:
                instanitated_rule = existential_variable_rule_instantiation(operation_rule, atom_current_state,constants)
                for rule in instanitated_rule:
                    new_rule = pattern_match_at_left_rule(rule, atom_current_state)
                    if derivation_at_right_rule(new_rule) != []:
                        enabled_actions = enabled_actions + derivation_at_right_rule(new_rule)
            else:
                substitution = predicate_existential_variables_instantiation(action_constraints,
                                                                             current_action_constraint,constants)
                if substitution != []:
                    new_operation_rules = []
                    for sub in substitution:
                        operation_rule_copy = _fast_deepcopy(operation_rule)
                        new_rule = []
                        for predicate in operation_rule_copy:
                            if predicate not in keywords:
                                new_rule.append(substitute_predicate(predicate, sub))
                            else:
                                new_rule.append(predicate)
                        new_operation_rules.append(new_rule)
                    instanitated_rule = []
                    for rule in new_operation_rules:
                        instanitated_rule.extend(existential_variable_rule_instantiation(rule, atom_current_state,constants))
                        for rule in instanitated_rule:
                            new_rule = pattern_match_at_left_rule(rule, atom_current_state)
                            new_action = derivation_at_right_rule(new_rule)
                            if new_action != []:
                                if new_action[0] not in enabled_actions:
                                    enabled_actions = enabled_actions + new_action
    if enabled_actions == []:
        for rule in final_constraints:
            instanitated_rule = existential_variable_rule_instantiation(rule, atom_current_state,constants)
            for rule in instanitated_rule:
                new_rule = pattern_match_at_left_rule(rule, atom_current_state)
                en_Act = derivation_at_right_rule(new_rule)
                if en_Act != []:
                    if en_Act[0] not in enabled_actions:
                        enabled_actions = enabled_actions + en_Act
    return enabled_actions


# Sent stage (Section 3.3): S = New(Ground(Sent), A_0 ∪ P ∪ D), i.e. the outgoing
# messages newly derived by the Sent rule set over the belief base, derived
# properties and enabled decisions D. Each derived send*(Receiver, p) atom is
# later redistributed to the addressed agents' received buffers. New(R,A)=LFP\A.
# (Here `sent_message_update` is the Sent rule set.)
def communication_analysis(current_agent, all_agents, sent_message_update, action_constraints, domain,
                           constants):
    sent_messages = []
    enableness_rule = []
    for enableness in sent_message_update:
        enableness_rule.append(enableness.split())

    instantiated_constraints = instantiate_rules(enableness_rule, domain, constants)
    if action_constraints != []:
        for constraint_copy in instantiated_constraints:
            constraint = _fast_deepcopy(constraint_copy)
            Cons = existential_variable_rule_instantiation(constraint, action_constraints, constants)
            for cons in Cons:
                new_cons = pattern_match_at_left_rule(cons, action_constraints)
                generated_info = derivation_at_right_rule(new_cons)
                if generated_info != []:
                    message_type = generated_info[0]['name']
                    agent_info = generated_info[0]['values_in_non_list'][0]
                    if agent_info == 'all':
                        received_agents = all_agents
                    elif agent_info == 'allother':
                        received_agents = _fast_deepcopy(all_agents)
                        received_agents.remove(current_agent)
                    else:
                        received_agents = [agent_info]
                    message_content = generated_info[1]
                    sent_messages.append((message_type, received_agents, message_content))
    return sent_messages
def transform_sent_msg(S):
    m=S[0]+'('+S[1][0]+')-' +transform_to_normalform(S[2])
    return m
def transform_received_msg(R):
    L=[]
    for r in R:
        m=r[0]+transform_to_normalform(r[1])
        L.append(m)
    return L
def enabled_events_generation(enabled,event_updates,atoms_current_state_copy,atoms_goal_state_copy,constants):
    """Translate one derived event instruction into an F_1 belief/goal update.

    `enabled` is a derived Events-stage instruction — insert(b) / delete(b) /
    delete(all) / adopt(g) / drop(g) — and this accumulates the corresponding
    change into `event_updates` (the add_beliefs / delete_beliefs / add_goals /
    delete_goals / sent_messages buckets), keeping the working atom/goal copies in
    sync so several instructions in one cycle compose correctly. This realises the
    per-instruction cases of the state-update function F_1 (Section 3.3).
    """
    if enabled[0] == "insert":
        if enabled[1] not in atoms_current_state_copy:
            event_updates['add_beliefs'].append(enabled[1])
            atoms_current_state_copy.append(enabled[1])
    elif enabled[0] == "delete":
        if enabled[1] in atoms_current_state_copy:
            event_updates["delete_beliefs"].append(enabled[1])
            atoms_current_state_copy.remove(enabled[1])
        elif enabled[1] == 'all':
            event_updates["delete_beliefs"] = atoms_current_state_copy
            atoms_current_state_copy = []
    elif enabled[0] == "adopt":
        if enabled[1] not in atoms_goal_state_copy and enabled[1] not in atoms_current_state_copy:
            event_updates['add_goals'].append(enabled[1])
            atoms_goal_state_copy.append(enabled[1])
            added_current_atom=_fast_deepcopy(enabled[1])
            added_current_atom['name']='a-goal-'+added_current_atom['name']
            atoms_current_state_copy.append(added_current_atom)
    elif enabled[0] == "drop":
        if enabled[1] in atoms_goal_state_copy:# and enabled[1] in atoms_current_state_copy:
            event_updates["delete_goals"].append(enabled[1])
            atoms_goal_state_copy.remove(enabled[1])
        elif enabled[1]== 'all':
            event_updates["delete_goals"] = atoms_goal_state_copy
            atoms_goal_state_copy = []
            A=[]
            for atom in atoms_current_state_copy:
                if atom['name'][0:7]!='a-goal-':
                    A.append(atom)
            atoms_current_state_copy=_fast_deepcopy(A)
        elif enabled[1]=='allgoals':
            event_updates["delete_goals"] =[predicate_information('allgoals',constants)]
            atoms_goal_state_copy = []
            atoms_current_state_copy=[]
    return (event_updates,atoms_current_state_copy,atoms_goal_state_copy)

def event_analysis(received_messages, event_processing, atoms_current_state, atoms_goal_state, domain, constants):
    """Events stage: R = New(Ground(Events), A_0 ∪ P ∪ M^r). Grounds the Events
    rules (`event_processing`) over the current model together with the received
    messages M^r (`received_messages`) and derives the belief/goal update
    instructions (insert/delete/adopt/drop) plus any outgoing messages. Each
    derived instruction is folded into an `event_updates` accumulator via
    `enabled_events_generation`; the result R is later consumed by F_1 to build
    the successor substate. Communication and non-communication rules are handled
    separately so message-triggered updates see the delivered messages.
    """
    event_updates = {"add_beliefs": [], "delete_beliefs": [], "add_goals": [], "delete_goals": [], "sent_messages": []}
    enableness_rule = []
    atoms_current_state_copy = _fast_deepcopy(atoms_current_state)
    atoms_goal_state_copy = _fast_deepcopy(atoms_goal_state)
    for enableness in event_processing:
        enableness_rule.append(enableness.split())
    instantiated_constraints = instantiate_rules(enableness_rule, domain, constants)

    communication_processing = []
    non_communication_processing = []
    communication_keywords = ["send:", "send!", "send?", "sent:", "sent!", "sent?"]
    for constraint in instantiated_constraints:
        flag = True
        for item in constraint:
            if item not in keywords:
                if item['name'] in communication_keywords:
                    flag = False
                    break
        if flag:
            non_communication_processing.append(constraint)
        else:
            communication_processing.append(constraint)
    processed_received_first_messages = []
    processed_received_second_messages = []
    flag_fatal_agent= False
    for m in received_messages:
        processed_received_first_messages.append(predicate_information(m[0], constants))
        processed_received_second_messages.append(m[1])
    for rule1 in instantiated_constraints:
        if flag_fatal_agent:
            break
        if rule1 in communication_processing:
            if received_messages != []:
                rule_copy = _fast_deepcopy(rule1)
                p1 = rule_copy[0]
                p2 = rule_copy[1]
                j = 0
                for msg in processed_received_first_messages:
                    sub1 = predicate_existential_variables_instantiation([msg], p1, constants)
                    sub2 = []
                    flag = False
                    if sub1 != []:
                        if p2['variables'] != []:
                            msg2 = processed_received_second_messages[j]
                            sub2 = predicate_existential_variables_instantiation([msg2], p2, constants)
                        elif p2['variables'] == [] and p2['values_in_non_list'] == ['_']:
                            msg2 = processed_received_second_messages[j]
                            if msg2['values_in_non_list'] != ['_']:
                                flag = True
                        if sub2 != []:
                            sub = [sub1[0] + sub2[0]]
                        else:
                            sub = sub1
                        if flag:
                            sub = []
                        rule_copy = _fast_deepcopy(rule1)
                        partial_instantiated = rule_partial_instantiation(rule_copy, sub)
                        fully_instantiated = []
                        for rule in partial_instantiated:
                            fully_instantiated = fully_instantiated + existential_variable_rule_instantiation(rule,atoms_current_state_copy,constants)
                        fully_instantiated_rep = rules_normal_representation(fully_instantiated, constants)
                        for rule in fully_instantiated:
                            msg=(transform_to_normalform(rule[0]),rule[1])
                            if msg in received_messages:
                                new_rule = [True]
                                i = 2
                                while i < len(rule):
                                    new_rule.append(rule[i])
                                    i = i + 1
                                new_rule = pattern_match_at_left_rule(new_rule, atoms_current_state_copy)
                                enabled = derivation_at_right_rule(new_rule)
                                if enabled != []:
                                    if enabled[0] not in keywords:
                                        message_type = enabled[0]['name']
                                        received_agents = enabled[0]['values_in_non_list']
                                        msg = (message_type, received_agents, enabled[1])
                                        enabled_rep=transform_sent_msg(msg)
                                        event_updates["sent_messages"].append(msg)
                                    else:
                                        E = enabled_events_generation(enabled, event_updates, atoms_current_state_copy,
                                                                      atoms_goal_state_copy,constants)
                                        event_updates = E[0]
                                        atoms_current_state_copy = E[1]
                                        atoms_goal_state_copy = E[2]
                    j = j + 1
        if rule1 in non_communication_processing:
            partial_instantiated = [rule1]
            fully_instantiated = []
            for rule in partial_instantiated:
                fully_instantiated = fully_instantiated + existential_variable_rule_instantiation(rule,
                                                                                                  atoms_current_state_copy,
                                                                                                  constants)
            fully_instantiated_rep=rules_normal_representation(fully_instantiated,constants)
            for rule in fully_instantiated:
                rule = pattern_match_at_left_rule(rule, atoms_current_state_copy)
                enabled = derivation_at_right_rule(rule)
                if enabled != []:
                    E=enabled_events_generation(enabled,event_updates,atoms_current_state_copy,atoms_goal_state_copy,constants)
                    event_updates=E[0]
                    atoms_current_state_copy=E[1]
                    if E[1]==[]:
                        flag_fatal_agent=True
                    atoms_goal_state_copy=E[2]
    return event_updates

#Action only change the belief base.
def state_transformer(enable_actions, current_state, action_specification, domain,constants):
    """Effect application F_2 (Section 3.3): apply the Effects of the selected
    outcomes to the current belief base to produce the successor belief base(s).

    For each enabled outcome, its guarded effect rule {phi_pre} outcome {phi_post}
    (in `action_specification`) is grounded and, where phi_pre holds, the belief
    base is updated by Add = {p | p in phi_post} and Del = {p | not p in phi_post}
    (B' = (B ∪ Add) \\ Del). Effect application is deterministic once the outcome
    is fixed.
    """
    current_beliefs = current_state
    Act_Name = []
    for i in enable_actions:
        Act_Name.append(i['name'])
    Act_Name = list(set(Act_Name))
    effect = []
    for key in action_specification:
        if key in Act_Name:
            effect.append(action_specification[key].split())

    instantiated_constraints = instantiate_rules(effect, domain, constants)
    next_state_beliefs = []
    for rule in instantiated_constraints:
        new_beliefs = _fast_deepcopy(current_state)
        pos = find_position_in_list(rule, 'implies')[0]
        remove_predicates = []
        add_predicates = []
        previous_not = False
        flag=False
        for predicate in rule[0:pos]:
            if predicate not in keywords:
                if predicate["name"] in list(action_specification.keys()):
                    current_enabled_action = predicate
                    if predicate['variables']==[]:
                        flag=True
                    break
        substitution = predicate_existential_variables_instantiation(enable_actions, current_enabled_action,constants)
        if substitution != []:
            rule = [x for x in rule if x != current_enabled_action]
            rule_copy = _fast_deepcopy(rule)

            for sub in substitution:
                count = 0
                while count < len(rule):
                    if rule[count] not in keywords:
                        rule[count] = substitute_predicate(rule[count], sub)
                    count = count + 1
                instantiated_rules = existential_variable_rule_instantiation(rule, current_beliefs,constants)
                for rule2 in instantiated_rules:
                    remove_predicates_copy = _fast_deepcopy(remove_predicates)
                    add_predicates_copy = _fast_deepcopy(add_predicates)
                    pos = find_position_in_list(rule2, 'implies')[0]
                    for predicate in rule2[pos + 1:]:
                        if predicate not in keywords:
                            if previous_not:
                                remove_predicates_copy.append(predicate)
                            else:
                                add_predicates_copy.append(predicate)
                            previous_not = False
                        elif predicate == 'not':
                            previous_not = True
                        else:
                            previous_not = False
                    new_rule = pattern_match_at_left_rule(rule2, current_beliefs)
                    if derivation_at_right_rule(new_rule) != []:
                        for predicate in add_predicates_copy:
                            new_beliefs.append(predicate)
                        for predicate in remove_predicates_copy:
                            new_beliefs.remove(predicate)
                        next_state_beliefs.append(new_beliefs)
                    new_beliefs = _fast_deepcopy(current_state)
                rule = _fast_deepcopy(rule_copy)
        elif flag:
            rule = [x for x in rule if x != current_enabled_action]
            remove_predicates_copy = _fast_deepcopy(remove_predicates)
            add_predicates_copy = _fast_deepcopy(add_predicates)
            pos = find_position_in_list(rule, 'implies')[0]
            for predicate in rule[pos + 1:]:
                if predicate not in keywords:
                    if previous_not:
                        remove_predicates_copy.append(predicate)
                    else:
                        add_predicates_copy.append(predicate)
                    previous_not = False
                elif predicate == 'not':
                    previous_not = True
                else:
                    previous_not = False
            new_rule = pattern_match_at_left_rule(rule, current_beliefs)
            if derivation_at_right_rule(new_rule) != []:
                for predicate in add_predicates_copy:
                    new_beliefs.append(predicate)
                for predicate in remove_predicates_copy:
                    new_beliefs.remove(predicate)
                next_state_beliefs.append(new_beliefs)

    return next_state_beliefs
#Test if state1 is a substate of state2.
def test_substate(state1, state2):
    if state1==[]:
        return False
    for i in state1:
        if i not in state2:
            return False
    return True

def equal_state(state1, state2):
    flag=True
    if state1.keys()==state2.keys():
        for key in state1:
            state1_beliefs=state1[key][0]
            state1_goals=state1[key][1]
            state2_beliefs = state2[key][0]
            state2_goals = state2[key][1]
            if not equal_substate(state1_beliefs,state2_beliefs) or state1_goals!=state2_goals:
                flag=False
    else:
        flag=False
    return flag

def state_reduction(state):
    reduced_state={}
    for key in state:
        if state[key][1]!=[]:
            reduced_state.update({key:(state[key][0],state[key][1][:1])})
        else:
            reduced_state.update({key:state[key]})
    return reduced_state

def system_error_check(state, System_Error_Messages,constants):
    for key in state:
        for error in System_Error_Messages:
            if predicate_information(error, constants) in state[key][0]:
                return True
    return False

def find_system_fatal_state(system):
    for key in system:
        state=system[key]
        for agent in state:
            B=state[agent][0]
            G=state[agent][1]
            if B==[] and G==[]:
                return key
    return 'None'


def remove_redundant_states(current_states, received_M_dict, remaining_goals_dict):
    """Deduplicate the BFS frontier when the same semantic state occurs more than
    once. Collapses duplicate `current_states` entries into the distinct triples
    (state, received-messages, remaining-goals), rebuilding the parallel
    `received_M_dict` / `remaining_goals_dict` so exploration proceeds over
    distinct semantic states rather than repeated ones (semantic determinism).
    """
    i = 0
    checked_states = []
    Triple = []
    while i < len(current_states):
        current_state=current_states[i]
        for state in current_state:
            if state not in checked_states:
                checked_states.append(state)
                received_messages = received_M_dict[state]
                remaining_goals = remaining_goals_dict[state]
                j = 0
                if state in current_states[i + 1:]:

                    while j < len(received_messages):
                        triple = (current_state, received_messages[j], remaining_goals[j])
                        if triple not in Triple:
                            Triple.append(triple)
                        j = j + 1
                else:
                    triple = (current_state, received_messages[j], remaining_goals[j])
                    Triple.append(triple)

        i=i+1
    current_states = []
    received_M_dict = {}
    remaining_goals_dict = {}
    for (current_state, received_M, remaining_G) in Triple:
        current_states.append(current_state)
        for key in current_state:
            if key in received_M_dict.keys():
                received_M_dict[key].append(received_M)
            else:
                received_M_dict.update({key: [received_M]})
            if key in remaining_goals_dict.keys():
                remaining_goals_dict[key].append(remaining_G)
            else:
                remaining_goals_dict.update({key: [remaining_G]})


    return current_states, received_M_dict, remaining_goals_dict


def system_generation(agents, knowledge_base, constraints_of_action_generation,enableness_of_actions, action_specification, sent_message_update, event_processing,domain,constants,dummy_agents,prior_beliefs,Fatal_Error_Messages,System_Error_Messages):
    """Build the induced transition system T_vGOAL (Definition 3) from a vGOAL program.

    This is a breadth-first exploration of the reachable *semantic states*
    s = (substate_1, …, substate_n), each substate_i = (B_i, G_i). Starting from
    the initial semantic state, the frontier `current_states` is repeatedly
    expanded: for every state we run one reasoning cycle per agent — the staged
    least-fixpoint evaluation of Section 3.3 (Knowledge → Decisions → Outcomes →
    Sent → Events, see the correspondence block above) — enumerate the enabled
    joint outcomes, apply the state-update functions F_1/F_2, and add the
    successor states/transitions. Semantically equivalent successors are merged
    via `_STATE_INDEX` (semantic determinism, Def. 3), keeping the state space
    over distinct semantic states rather than execution histories.

    Rule-set parameters use legacy names: `constraints_of_action_generation` is
    the Decisions rule set, `enableness_of_actions` the Outcomes rule set, and
    `action_specification` the Effects. Returns a 9-tuple whose first three
    elements are the (labelled) system, the transitions, and the per-state
    property labelling; see the `return` at the end for the full contents.
    """
    _clear_memoization_caches()  # fresh caches per run (domain/constants differ between cases)
    _STATE_INDEX.clear()
    initial_state = {}
    initial_state_rep = {}
    #Record intial goals of each agent within the autonomous system
    initial_remaining_goals={}
    all_agents_name=[]
    for agent in agents:
        if prior_beliefs!=[]:
            if agent.name not in dummy_agents:
                agent.belief_base.extend(prior_beliefs)
        all_agents_name.append(agent.name)
        B = process_beliefs(agent.belief_base,constants)
        G = process_belief_list(agent.goals,constants)
        if G!=[]:
            initial_remaining_goals.update({agent.name:G[1:]})
            initial_state.update({agent.name:(B,G[:1])})
        else:
            initial_remaining_goals.update({agent.name: []})
            initial_state.update({agent.name: (B, G)})

        normal_B = state_normal_representation(B)
        normal_G = state_list_normal_representation(G[:1])
        initial_state_rep.update({agent.name: (normal_B, normal_G)})
    initial_remaining_goals_rep=system_goals_normal_representation(initial_remaining_goals)
    if prior_beliefs!=[]:
        processed_prior_beliefs = process_beliefs(prior_beliefs, constants)
        prior_beliefs_name = []
        for b in processed_prior_beliefs:
            if b['name'] not in prior_beliefs_name:
                prior_beliefs_name.append(b['name'])

    system = {}
    system_rep={}
    state = {}
    state_next_states_dict={}
    transitions = []
    count_transition = 1
    count_goal = 0
    state_transitions_dict = {}
    belief_properties={'B':[],'P':[]}
    belief_properties_rep={'B':[],'P':[]}
    state_properties = {}
    state_properties_rep = {}
    if prior_beliefs!=[]:
        state_prior_beliefs_dict={'I':processed_prior_beliefs}
        state_prior_beliefs_rep_dict={'I':prior_beliefs}
    else:
        state_prior_beliefs_rep_dict ={}
    count = 1


    initial_state_copy=_fast_deepcopy(initial_state)
    system['I'] = initial_state_copy
    _index_state('I', initial_state_copy)
    system_rep['I'] =transform_multi_states_normal(system['I'])

    initial_rep = system_state_normal_representation(initial_state_copy)
    current_states = [{"I": initial_state}]
    current_states_rep = [{"I": initial_rep}]
    adopted_goals_dict = {}
    adopted_goals_dict_rep = {}
    received_messages={}
    for agent in agents:
        received_messages.update({agent.name:agent.received_messages})
    received_M_dict = {'I':[received_messages]}
    remaining_goals_dict = {'I': [initial_remaining_goals]}
    remaining_goals_dict_rep = {'I': [initial_remaining_goals_rep]}

    # ---- BFS frontier expansion: process every semantic state on the frontier,
    #      collecting its successors into next_states for the next round. ----
    while current_states != []:
        all_s = []
        for s in current_states:
            all_s.extend(s.keys())

        received_M_dict_new = {}
        remaining_goals_dict_new = {}

        next_states=[]
        next_states_rep=[]
        substate_dict = {}
        substate_dict_rep = {}
        substate_properties_dict = {}
        substate_properties_dict_rep = {}
        current_states_copy=_fast_deepcopy(current_states)

        count_item=0
        empty_received_M={}
        for agent in agents:
            empty_received_M.update({agent.name:[]})

        for item in current_states_copy:
            enabled_action_dict = {}
            enabled_action_dict_rep = {}
            enabled_sent_messages_dict = {}

            for key in item:
                state_key = _fast_deepcopy(key)
                state = item[key]
            current_state = key

            N_item = current_states_copy[:count_item + 1].count(key)
            processed_received_messages = {}
            if current_state in received_M_dict.keys():
                processed_received_messages=_fast_deepcopy(received_M_dict[current_state][N_item])
            else:
                received_M_dict.update({current_state: [empty_received_M]})

            # --- Case 1: a system-error state -> transition to a "System Crashed" state. ---
            if system_error_check(state, System_Error_Messages, constants):
                state_keys=[current_state]
                if current_state not in state_next_states_dict.keys():
                    next_state={}
                    next_state_rep = []
                    for agent in state:
                        B=state[agent][0]
                        for error in System_Error_Messages:
                            e=predicate_information(error, constants)
                            if e in B:
                                if agent in next_state.keys():
                                    next_state[agent][0].append(e)
                                else:
                                    next_state.update({agent:([e],[])})
                    next_state_rep=transform_multi_states_normal(next_state)
                    k = _find_equal_state(next_state)
                    flag = (k is None)
                    if flag:
                        state_keys.append("S" + str(count))
                        next_states.append({"S" + str(count): next_state})
                        transitions.append(
                            {"Transition" + str(count_transition): (current_state, ['System Crashed'], "S" + str(count))})
                        state_next_states_dict.update({current_state: [(['System Crashed'],{"S" + str(count): next_state},empty_received_M)]})
                        system["S" + str(count)] = next_state
                        _index_state("S" + str(count), next_state)
                        system_rep["S" + str(count)] = next_state_rep
                        count = count + 1
                    else:
                        state_keys.append(k)
                        next_states.append({k: system[k]})
                        transitions.append(
                            {"Transition" + str(count_transition): (current_state, ['System Crashed'], k)})
                        state_next_states_dict.update({current_state: [(['System Crashed'],k,empty_received_M)]})
                    count_transition = count_transition + 1
                for key in state_keys:
                    state=system[key]
                    for name in state:
                        current_belief_base = state[name][0]
                        P = properties_generation(current_belief_base, belief_properties, belief_properties_rep,
                                          knowledge_base, domain, constants, dummy_flag)
                        belief_properties = P[0]
                        belief_properties_rep = P[1]
                        atom_current = P[2]
                        atom_current_rep = P[3]
                        if key in state_properties.keys():
                            state_properties[key][name] = ([state[name], atom_current])
                            state_properties_rep[key][name] = state_normal_representation(atom_current)
                        else:
                            state_properties.update({key: {name: [state[name], atom_current]}})
                            state_properties_rep.update(
                                {key: {name: state_normal_representation(atom_current)}})

                state_transitions_dict.update(
                            {current_state: [("Transition" + str(count_transition), ['System Crashed'])]})




            # --- Case 2: a normal state. Either reuse successors already computed
            #     for this semantic state (semantic determinism), or run the staged
            #     reasoning cycle to compute them for the first time. ---
            else:
                flag_compute = False
                # Case 2a: successors already computed for this state + received messages -> reuse them.
                if current_state in state_next_states_dict.keys():

                    NS = []
                    next_received_M_dict={}
                    for (received_M, key, next_RM) in state_next_states_dict[current_state]:
                        if processed_received_messages==received_M:
                            NS.append({key:system[key]})
                            next_received_M_dict.update({key: next_RM})

                    if NS!=[]:
                        old_states = []
                        new_states = []

                        count_NS = 0

                        next_state_remaining_goals={}

                        for s in NS:
                            flag_trans=False
                            transition=[]
                            for next in s:
                                for trans in transitions:
                                    for key in trans:
                                        if trans[key][0] == current_state and trans[key][2] == next:
                                            transition = trans[key][1]
                                            flag_trans = True
                                            break
                                    if flag_trans:
                                        break

                            state_remaining_goals = _fast_deepcopy(remaining_goals_dict[current_state][N_item])
                            new_state_remaining_goals = _fast_deepcopy(state_remaining_goals)
                            for key in s:
                                next_received_messages = _fast_deepcopy(next_received_M_dict[key])
                                for name in system[key]:
                                    for item in system[key][name][0]:
                                        if transform_to_normalform(item) in Fatal_Error_Messages:
                                            new_state_remaining_goals[name] = []
                                            break
                                next_state_remaining_goals.update({key: new_state_remaining_goals})


                            new_S = _fast_deepcopy(system[key])

                            for agent in agents:
                                name = agent.name
                                next_goal = new_S[name][1]
                                if name not in dummy_agents:
                                    # The goal depends on the next remaining goal.
                                    if next_goal != []:
                                        if len(next_goal[0]) == 1:
                                            agent_remaining_goals = _fast_deepcopy(new_state_remaining_goals[name])
                                            next_goal_rep = state_list_normal_representation(next_goal)
                                            if next_goal_rep[0] in agent.goals:
                                                remaining_goals = _fast_deepcopy(agent_remaining_goals)
                                                next_state_remaining_goals[key][name] = remaining_goals[1:]
                                                new_S[name] = (new_S[name][0], [])
                                                if remaining_goals != []:
                                                    new_S[name] = (new_S[name][0], remaining_goals[:1])
                                    else:
                                        agent_remaining_goals = _fast_deepcopy(new_state_remaining_goals[name])
                                        if agent_remaining_goals != []:
                                            new_S[name] = (new_S[name][0], agent_remaining_goals[:1])
                                            next_state_remaining_goals[key][name] = agent_remaining_goals[1:]

                            flag = True
                            next_state = key
                            if not equal_state(new_S, system[key]):
                                k = _find_equal_state(new_S)
                                if k is not None:
                                        flag = False
                                        if key not in old_states:
                                            old_states.append({key: system[key]})
                                        if k not in new_states:
                                            new_states.append({k: system[k]})
                                        next_state=k

                                        if (processed_received_messages, k, next_received_messages) not in state_next_states_dict[current_state]:
                                            state_next_states_dict[current_state].append(
                                                (processed_received_messages, k, next_received_messages))

                                        tr = (current_state, transition, k)
                                        if equal_transition(transitions, tr):
                                            transitions.append({"Transition" + str(count_transition): tr})
                                            count_transition = count_transition + 1

                            else:

                                flag = False
                            if flag:

                                if key not in old_states:
                                    old_states.append({key: system[key]})
                                new_states.append({'S' + str(count): new_S})

                                state_remaining_goals = _fast_deepcopy(next_state_remaining_goals[key])
                                remaining_goals_dict_new.update({'S' + str(count): [state_remaining_goals]})
                                received_M_dict_new.update({"S" + str(count): [next_received_messages]})



                                system.update({"S" + str(count): new_S})
                                _index_state("S" + str(count), new_S)

                                system_rep.update({"S" + str(count): transform_multi_states_normal(new_S)})

                                if current_state in state_next_states_dict.keys():
                                    if (processed_received_messages, "S" + str(count), next_received_messages) not in state_next_states_dict[
                                        current_state]:
                                        state_next_states_dict[current_state].append((processed_received_messages, "S" + str(count), next_received_messages))
                                else:
                                    state_next_states_dict.update({current_state: [(processed_received_messages, "S" + str(count), next_received_messages)]})
                                transitions.append(
                                    {"Transition" + str(count_transition): (
                                    current_state, transition, "S" + str(count))})
                                key = 'S' + str(count)
                                for agent in agents:
                                    name = agent.name
                                    substate = new_S[name]
                                    current_belief_base = substate[0]
                                    focused_goal_base = substate[1]
                                    P = properties_generation(current_belief_base, belief_properties,
                                                              belief_properties_rep,
                                                              knowledge_base, domain, constants, dummy_flag)
                                    belief_properties = P[0]
                                    belief_properties_rep = P[1]
                                    atom_current = P[2]
                                    atom_current_rep = P[3]

                                    if key in state_properties.keys():
                                        state_properties[key][name] = ([state[name], atom_current])
                                        state_properties_rep[key][name] = state_normal_representation(atom_current)
                                    else:
                                        state_properties.update({key: {name: [state[name], atom_current]}})
                                        state_properties_rep.update(
                                            {key: {name: state_normal_representation(atom_current)}})
                                count = count + 1
                                count_transition = count_transition + 1
                                count_NS = count_NS + 1
                            else:
                                state_remaining_goals = _fast_deepcopy(next_state_remaining_goals[key])
                                if next_state not in remaining_goals_dict_new.keys():
                                    remaining_goals_dict_new.update({next_state: [state_remaining_goals]})
                                else:
                                    remaining_goals_dict_new[next_state].append(state_remaining_goals)
                                if next_state in received_M_dict_new.keys():
                                    received_M_dict_new[next_state].append(next_received_messages)
                                else:
                                    received_M_dict_new.update({next_state: [next_received_messages]})
                                count_NS = count_NS + 1


                        NS = [x for x in NS if x not in old_states]

                        NS=NS+new_states
                        next_states = next_states + NS
                    else:
                        flag_compute = True



                # Case 2b: first visit to this semantic state -> run the staged
                # reasoning cycle (Section 3.3) to derive its successors: per agent
                # compute properties/decisions (action_constraints_analysis),
                # outcomes (action_enableness_analysis) and messages
                # (communication_analysis), process events (event_analysis), then
                # apply the state-update functions to build the successor substates.
                if flag_compute or current_state not in state_next_states_dict.keys():

                    key=current_state
                    state_remaining_goals = _fast_deepcopy(remaining_goals_dict[current_state][N_item])
                    new_substate_remaining_goals_dict = {}
                    new_substate_remaining_goals_rep_dict = {}

                    for agent in agents:
                        enabled_sent_messages = []
                        name = agent.name
                        remaining_goals = state_remaining_goals[name]
                        dummy_flag = False
                        if name in dummy_agents:
                            dummy_flag = True
                        active_flag = True




                        '''
                        # Evaluate if the agent is inactive by check if it contains fatal error messages.
                        for item in state[name][0]:
                            if transform_to_normalform(item) in Fatal_Error_Messages:
                                active_flag = False
                                break
                        '''


                        # An agent will drop all goals if it encounters a fatal error.
                        if not active_flag:
                            new_substate_remaining_goals_dict.update({name: []})
                            state[name] = (state[name][0], [])
                            substate_dict[name] = (state[name][0], [])

                        # substate_goal stores te state generate at each subgoal level (for each agent)
                        substate = state[name]
                        current_belief_base = substate[0]
                        focused_goal_base = substate[1]
                        P = properties_generation(current_belief_base, belief_properties, belief_properties_rep,
                                                  knowledge_base, domain, constants, dummy_flag)

                        belief_properties = P[0]
                        belief_properties_rep = P[1]
                        atom_current = P[2]
                        atom_current_rep = P[3]
                        if key in state_properties.keys():
                            state_properties[key][name] = ([state[name], atom_current])
                            state_properties_rep[key][name] = state_normal_representation(atom_current)
                        else:
                            state_properties.update({key: {name: [state[name], atom_current]}})
                            state_properties_rep.update({key: {name: state_normal_representation(atom_current)}})

                        atom_current_desired = _fast_deepcopy(atom_current)
                        if focused_goal_base == [] and remaining_goals == [] and not dummy_flag:
                            enabled_action_dict[name] = []
                            substate_dict.update({name: substate})
                            substate_dict_rep.update({name: transform_mental_states_normal(substate)})
                            atom_current_desired = _fast_deepcopy(atom_current)
                            enabled_sent_messages_dict.update({name: enabled_sent_messages})



                        elif focused_goal_base != [] and active_flag and not dummy_flag :

                            substate_dict.update({name: substate})

                            substate_dict_rep.update({name: transform_mental_states_normal(substate)})

                            atom_current_rep = state_normal_representation(atom_current)

                            substate_properties_dict.update({name: atom_current})

                            substate_properties_dict_rep.update({name: atom_current_rep})

                            # Current focus is the MAS is focusing on.

                            if substate[1] != []:
                                current_focus = substate[1][0]
                            else:
                                current_focus = []


                            P = properties_generation(current_focus, belief_properties, belief_properties_rep,

                                                      knowledge_base, domain, constants, dummy_flag)

                            belief_properties = P[0]

                            belief_properties_rep = P[1]

                            atom_goal = P[2]

                            atom_goal_rep = P[3]

                            if atom_goal != []:

                                desired_beliefs = []

                                for atom in atom_goal:

                                    if atom not in atom_current:

                                        atom_copy = _fast_deepcopy(atom)

                                        atom_copy['name'] = 'a-goal-' + atom_copy['name']

                                        if atom_copy not in atom_current:
                                            desired_beliefs.append(atom_copy)

                                atom_current_desired.extend(desired_beliefs)


                            ACA = action_constraints_analysis(constraints_of_action_generation, atom_current_desired,

                                                              atom_goal, domain,

                                                              constants)

                            enabled_constraints = ACA[0]

                            All_Act_Cons_Name = ACA[1]

                            enabled_constraints = sum(enabled_constraints, [])

                            enabled_constraints_rep = state_normal_representation(enabled_constraints)

                            enabled_constraints_rep = list(set(enabled_constraints_rep))

                            enabled_constraints = []

                            for i in enabled_constraints_rep:
                                enabled_constraints.append(predicate_information(i, constants))

                            enabled_actions = action_enableness_analysis(enableness_of_actions, atom_current,

                                                                         enabled_constraints, domain, All_Act_Cons_Name,

                                                                         constants)

                            enabled_actions_rep = state_normal_representation(enabled_actions)

                            enabled_action_dict.update({name: enabled_actions})

                            enabled_action_dict_rep.update({name: enabled_actions_rep})

                            if enabled_actions == []:
                                enabled_sent_messages = communication_analysis(name, all_agents_name,
                                                                               sent_message_update,

                                                                               enabled_constraints, domain, constants)

                            enabled_sent_messages_dict.update({name: enabled_sent_messages})

                            agent.sent_messages = agent.sent_messages + enabled_sent_messages



                        elif dummy_flag:

                            substate_dict.update({name: substate})

                            substate_dict_rep.update({name: transform_mental_states_normal(substate)})
                            # state propeties is the same as the current beliefs
                            atom_current_rep = state_normal_representation(atom_current)
                            atom_goal = []
                            atom_current_desired = atom_current

                            substate_properties_dict.update({name: atom_current})

                            substate_properties_dict_rep.update({name: atom_current_rep})

                            ACA = action_constraints_analysis(constraints_of_action_generation, atom_current_desired,
                                                              atom_goal, domain,

                                                              constants)

                            enabled_constraints = ACA[0]

                            All_Act_Cons_Name = ACA[1]

                            enabled_constraints = sum(enabled_constraints, [])

                            enabled_constraints_rep = state_normal_representation(enabled_constraints)

                            enabled_constraints_rep = list(set(enabled_constraints_rep))

                            enabled_constraints = []

                            for i in enabled_constraints_rep:
                                enabled_constraints.append(predicate_information(i, constants))

                            enabled_sent_messages = communication_analysis(name, all_agents_name, sent_message_update,

                                                                           enabled_constraints, domain,

                                                                           constants)

                            enabled_sent_messages_dict.update({name: enabled_sent_messages})

                            agent.sent_messages = agent.sent_messages + enabled_sent_messages

                        else:
                            enabled_sent_messages_dict.update({name: []})
                            substate_dict.update({name: substate})
                            substate_dict_rep.update({name: transform_mental_states_normal(substate)})
                            atom_current_rep = state_normal_representation(atom_current)
                            substate_properties_dict.update({name: atom_current})
                            substate_properties_dict_rep.update({name: atom_current_rep})
                        if active_flag:
                            last_received_messages=received_M_dict[key][N_item][name]

                            enabled_event_update = event_analysis(last_received_messages, event_processing,
                                                                  atom_current_desired, atom_goal,
                                                                  domain, constants)
                            if enabled_event_update['sent_messages'] != []:
                                agent.sent_messages = agent.sent_messages + enabled_event_update['sent_messages']
                                enabled_sent_messages_dict[agent.name] = agent.sent_messages

                            inserted_beliefs = enabled_event_update['add_beliefs']
                            deleted_beliefs = enabled_event_update['delete_beliefs']
                            adopted_goals = enabled_event_update['add_goals']
                            adopted_goals_rep = state_normal_representation(adopted_goals)
                            dropped_goals = enabled_event_update['delete_goals']

                            if deleted_beliefs != []:
                                new_beliefs = [x for x in substate_dict[name][0] if x not in deleted_beliefs]
                                substate_dict[name] = (new_beliefs, substate_dict[name][1])
                            if inserted_beliefs != []:
                                substate_dict[name] = (
                                substate_dict[name][0] + inserted_beliefs, substate_dict[name][1])

                            fatal_flag = False
                            if dropped_goals == [predicate_information('allgoals', constants)]:
                                substate_dict[name] = (inserted_beliefs, [])
                                new_substate_remaining_goals_dict.update({name: []})
                                fatal_flag = True
                                state_remaining_goals[name] = []
                            elif dropped_goals != []:
                                if substate_dict[name][1] != []:
                                    substate_goal_copy = _fast_deepcopy(substate_dict[name][1][0])
                                    for goal in dropped_goals:
                                        if goal in substate_goal_copy:
                                            substate_goal_copy.remove(goal)
                                    if substate_goal_copy != []:
                                        substate_dict[name] = (
                                            substate_dict[name][0], [substate_goal_copy])
                                    elif substate_goal_copy == [] and adopted_goals == []:
                                        substate_dict[name] = (substate_dict[name][0], [[]])
                                    else:
                                        substate_dict[name] = (substate_dict[name][0], [[]])


                            if adopted_goals != [] and not fatal_flag:
                                for goal in adopted_goals:
                                    if goal not in substate_dict[name][1][0]:
                                        substate_dict[name] = (
                                            substate_dict[name][0],
                                            [substate_dict[name][1][0] + [goal]])
                                        substate_dict_rep[name] = transform_mental_states_normal(substate_dict[name])
                            if name in adopted_goals_dict.keys() and not fatal_flag:
                                adopted_goals_dict[name] = adopted_goals_dict[name] + adopted_goals
                                adopted_goals_dict_rep[name] = adopted_goals_dict_rep[name] + adopted_goals_rep
                            else:
                                adopted_goals_dict.update({name: adopted_goals})
                                adopted_goals_dict_rep.update({name: adopted_goals_rep})

                    new_substate_dict = {}
                    new_substate_rep_dict = {}

                    original_state_remaing_goals = _fast_deepcopy(state_remaining_goals)
                    for agent in agents:
                        possible_next_beliefs = []
                        name = agent.name
                        if name not in new_substate_remaining_goals_dict.keys():
                            new_substate_remaining_goals_dict.update({name: []})
                            new_substate_remaining_goals_rep_dict.update({name: []})
                        if name in dummy_agents:
                            dummy_flag = True
                        else:
                            dummy_flag = False
                        substate = substate_dict[name]
                        current_belief_base = substate[0]
                        subgoal = substate_dict[name][1]

                        subgoal_copy = _fast_deepcopy(subgoal)

                        temporary_goals = adopted_goals_dict[name]
                        temporary_goals_rep = adopted_goals_dict_rep[name]
                        flag_next=False
                        if name in enabled_action_dict.keys():
                            if enabled_action_dict[name] != []:
                                flag_next = True
                                en_actions = enabled_action_dict[name]
                                possible_next_beliefs = possible_next_beliefs + state_transformer(en_actions,
                                                                                                  current_belief_base,
                                                                                                  action_specification,
                                                                                                  domain, constants)


                        if not flag_next:
                            possible_next_beliefs.append(current_belief_base)

                        for item in possible_next_beliefs:
                            agent_remaining_goals = _fast_deepcopy(original_state_remaing_goals[name])
                            P = properties_generation(item, belief_properties, belief_properties_rep,
                                                      knowledge_base,
                                                      domain, constants, dummy_flag)
                            belief_properties = P[0]
                            belief_properties_rep = P[1]
                            atoms_item = P[2]
                            atoms_item_rep = P[3]

                            new_subgoal = _fast_deepcopy(subgoal)
                            new_subgoal_rep = state_list_normal_representation(new_subgoal)

                            if subgoal != []:
                                for goal in subgoal_copy[0]:
                                    if goal in atoms_item and goal in new_subgoal[0]:
                                        new_subgoal[0].remove(goal)
                                        if goal in temporary_goals:
                                            if goal in adopted_goals_dict[name]:
                                                adopted_goals_dict[name].remove(goal)
                                                adopted_goals_dict_rep[name].remove(
                                                    transform_to_normalform(goal))
                                        if new_subgoal == [[]]:
                                            new_subgoal = []
                                        substate_dict[name] = (substate_dict[name][0], new_subgoal)

                            if new_subgoal != []:
                                P = properties_generation(new_subgoal[0], belief_properties,
                                                          belief_properties_rep,
                                                          knowledge_base,
                                                          domain, constants, dummy_flag)
                            else:
                                P = properties_generation([], belief_properties,
                                                          belief_properties_rep,
                                                          knowledge_base,
                                                          domain, constants, dummy_flag)

                            belief_properties = P[0]
                            belief_properties_rep = P[1]
                            atoms_subgoal = P[2]
                            atoms_subgoal_rep = P[3]

                            # The current goal is achieved.
                            if test_substate(atoms_subgoal, atoms_item):
                                if agent_remaining_goals != []:
                                    focused_goal = agent_remaining_goals[:1]
                                    new_agent_remaining_goals = agent_remaining_goals[1:]
                                else:
                                    focused_goal = []
                                    new_agent_remaining_goals = []

                                adopted_goals_dict[name] = []
                                adopted_goals_dict_rep[name] = []
                                if name in new_substate_dict.keys():
                                    new_substate_dict[name].append((item, focused_goal))
                                    new_substate_rep_dict[name].append((state_normal_representation(item),
                                                                        state_list_normal_representation(
                                                                            focused_goal)))

                                else:
                                    new_substate_dict.update({name: [(item, focused_goal)]})
                                    new_substate_rep_dict.update({name: [(state_normal_representation(item),
                                                                          state_list_normal_representation(
                                                                              focused_goal))]})

                                new_substate_remaining_goals_dict[name].append(new_agent_remaining_goals)
                            # The current goal is not accomplished.
                            else:
                                new_agent_remaining_goals = _fast_deepcopy(agent_remaining_goals)
                                if name in new_substate_dict.keys():
                                    new_substate_dict[name].append((item, new_subgoal))
                                    new_substate_rep_dict[name].append(
                                        (state_normal_representation(item), new_subgoal_rep))

                                else:
                                    new_substate_dict.update({name: [(item, new_subgoal)]})
                                    new_substate_rep_dict.update(
                                        {name: [(state_normal_representation(item), new_subgoal_rep)]})
                                new_substate_remaining_goals_dict[name].append(new_agent_remaining_goals)
                                if new_agent_remaining_goals != []:
                                    new_substate_remaining_goals_rep_dict[name].append(
                                        state_list_normal_representation(new_agent_remaining_goals))



                    possible_next_states = [{}]
                    possible_next_states_remaining_goals = [{}]
                    current_state_info_copy = _fast_deepcopy(state)
                    enabled_action_sent_messages_flatten = [[]]

                    for key in new_substate_dict:
                        possible_next_states_new = []
                        possible_next_states_remaining_goals_new = []
                        i = 0
                        for substate in new_substate_dict[key]:
                            j = 0
                            for item in possible_next_states:
                                item_copy = _fast_deepcopy(item)
                                item_copy.update({key: substate})
                                possible_next_states_new.append(item_copy)
                                state_remaining_goals_copy = _fast_deepcopy(possible_next_states_remaining_goals[j])
                                state_remaining_goals_copy.update({key: []})
                                if i < len(new_substate_remaining_goals_dict[key]):
                                    state_remaining_goals_copy[key] = new_substate_remaining_goals_dict[key][i]

                                if possible_next_states_remaining_goals_new == []:
                                    possible_next_states_remaining_goals_new = [state_remaining_goals_copy]
                                else:
                                    possible_next_states_remaining_goals_new.append(state_remaining_goals_copy)
                                j = j + 1
                            i = i + 1
                        possible_next_states = _fast_deepcopy(possible_next_states_new)
                        possible_next_states_remaining_goals = _fast_deepcopy(
                            possible_next_states_remaining_goals_new)
                        enabled_action_sent_messages_flatten_new = []
                        if key in enabled_action_dict.keys() and enabled_action_dict[key] != []:
                            enabled_action_sent_messages_flatten_new = []
                            for action in enabled_action_dict_rep[key]:
                                action_info = key + str(": ") + action
                                for item in enabled_action_sent_messages_flatten:
                                    enabled_action_sent_messages_flatten_new.append(item + [action_info])

                        if (enabled_sent_messages_dict[key] != [] and substate_dict[key][
                            1] != []) or key in dummy_agents:
                            sent_messages = []
                            for en_msg in enabled_sent_messages_dict[key]:
                                M = transform_to_normalform(en_msg[-1])
                                en_msg_reform = _fast_deepcopy(en_msg)
                                en_msg_reform = (en_msg_reform[0], en_msg_reform[1], M)
                                sent_msg_info = key + str(": ") + str(en_msg_reform)
                                sent_messages.append(sent_msg_info)

                            for item in enabled_action_sent_messages_flatten:
                                item.extend(sent_messages)

                        if enabled_action_sent_messages_flatten_new != []:
                            enabled_action_sent_messages_flatten = _fast_deepcopy(
                                enabled_action_sent_messages_flatten_new)


                    # Only actions can change the prior beliefs.
                    # Only when the number of active agents is greater than 1, we need to calibrate the prior beliefs.
                    # Calculate the number of active agents
                    if prior_beliefs != []:
                        prior_beliefs_list = []
                        prior_beliefs = state_prior_beliefs_dict[state_key]
                        prior_beliefs_rep = state_prior_beliefs_rep_dict[state_key]
                        if empty_dict(enabled_action_dict):
                            prior_beliefs_list = [state_prior_beliefs_dict[state_key]] * len(possible_next_states)
                        else:
                            for state in possible_next_states:
                                old_prior_B = _fast_deepcopy(prior_beliefs)
                                old_prior_B_rep = _fast_deepcopy(prior_beliefs_rep)

                                delete_beliefs = []
                                delete_beliefs_rep = []
                                add_beliefs = []
                                add_beliefs_rep = []
                                for name in state:
                                    beliefs = _fast_deepcopy(state[name][0])
                                    prior_B = []
                                    active_flag = True
                                    if transform_to_normalform(state[name][0][0]) in Fatal_Error_Messages:
                                        active_flag = False
                                    if name not in dummy_agents and active_flag:
                                        for b in beliefs:
                                            if b['name'] in prior_beliefs_name:
                                                prior_B.append(b)
                                        prior_B_rep = state_normal_representation(prior_B)
                                        add_beliefs_rep.extend(list(set(prior_B_rep) - set(old_prior_B_rep)))
                                        delete_beliefs_rep.extend(list(set(old_prior_B_rep) - set(prior_B_rep)))
                                PB = list(set(old_prior_B_rep).union(set(add_beliefs_rep)))
                                new_prior_B_rep = [x for x in PB if x not in delete_beliefs_rep]
                                new_prior_B = process_beliefs(new_prior_B_rep, constants)
                                if set(new_prior_B_rep) != set(old_prior_B_rep):
                                    for name in state:
                                        active_flag = True
                                        if transform_to_normalform(state[name][0][0]) in Fatal_Error_Messages:
                                            active_flag = False
                                        beliefs = _fast_deepcopy(state[name][0])
                                        goals = _fast_deepcopy(state[name][1])
                                        updated_beliefs = []
                                        if name not in dummy_agents and active_flag:
                                            for b in beliefs:
                                                if b['name'] not in prior_beliefs_name:
                                                    updated_beliefs.append(b)
                                            updated_beliefs.extend(new_prior_B)
                                            state[name] = (updated_beliefs, goals)

                                prior_beliefs_list.append(new_prior_B)



                    for agent in agents:
                        agent.received_messages = []
                    for agent in agents:
                        sender_name = agent.name
                        if agent.sent_messages != []:
                            for sent_message in agent.sent_messages:
                                receivers_name = sent_message[1]
                                receivers = []
                                for name in receivers_name:
                                    for a in agents:
                                        if a.name == name:
                                            receivers.append(a)
                                            break
                                for receiver in receivers:
                                    if sent_message[0] == "send:":
                                        msg = "sent:(" + sender_name + ")"
                                        receiver.received_messages.append((msg, sent_message[2]))
                                    elif sent_message[0] == "send!":
                                        msg = "sent!(" + sender_name + ")"
                                        receiver.received_messages.append((msg, sent_message[2]))
                                    else:
                                        msg = "sent?(" + sender_name + ")"
                                        receiver.received_messages.append((msg, sent_message[2]))
                        agent.sent_messages = []

                    next_received_M={}
                    for agent in agents:
                        name=agent.name
                        next_received_M.update({name:agent.received_messages})
                    i = 0
                    while i < len(possible_next_states):
                        state = possible_next_states[i]
                        state_remaining_goals = possible_next_states_remaining_goals[i]
                        if prior_beliefs != []:
                            state_prior_beliefs = prior_beliefs_list[i]
                        if i < len(enabled_action_sent_messages_flatten):
                            communication = enabled_action_sent_messages_flatten[i]
                        else:
                            communication = []

                        _hit = _find_equal_state(state)
                        flag = (_hit is None)
                        if not flag:
                            next_state = _hit

                        if flag:
                            next_states.append({"S" + str(count): state})
                            if prior_beliefs != []:
                                state_prior_beliefs_dict.update({"S" + str(count): state_prior_beliefs})
                                state_prior_beliefs_rep_dict.update(
                                    {"S" + str(count): state_normal_representation(state_prior_beliefs)})

                            transitions.append(
                                {"Transition" + str(count_transition): (current_state, communication, "S" + str(count))})
                            if current_state in state_next_states_dict.keys():
                                if (processed_received_messages, "S" + str(count),next_received_M) not in state_next_states_dict[current_state]:
                                    state_next_states_dict[current_state].append(
                                        (processed_received_messages, "S" + str(count), next_received_M))

                            else:
                                state_next_states_dict.update({current_state: [(processed_received_messages,"S" + str(count),next_received_M)]})


                            received_M_dict_new.update({"S" + str(count): [next_received_M]})

                            remaining_goals_dict_new.update({"S" + str(count): [state_remaining_goals]})
                            count_transition = count_transition + 1
                            system["S" + str(count)] = state
                            _index_state("S" + str(count), state)
                            system_rep["S" + str(count)] = transform_multi_states_normal(state)
                            count = count + 1
                        else:
                            next_states.append({next_state: state})
                            tr = (current_state, communication, next_state)

                            if current_state in state_next_states_dict.keys():
                                # Only record the result of communication
                                if current_state != next_state:
                                    if (processed_received_messages,next_state) not in state_next_states_dict[current_state]:
                                        state_next_states_dict[current_state].append((processed_received_messages,next_state,next_received_M))
                            else:
                                if current_state != next_state:
                                    state_next_states_dict.update({current_state: [(processed_received_messages,next_state,next_received_M)]})

                            if next_state in received_M_dict_new.keys():
                                received_M_dict_new[next_state].append(next_received_M)
                            else:
                                received_M_dict_new.update({next_state: [next_received_M]})

                            if next_state not in remaining_goals_dict_new.keys():
                                remaining_goals_dict_new.update({next_state: [state_remaining_goals]})
                            else:
                                remaining_goals_dict_new[next_state].append(state_remaining_goals)


                            if equal_transition(transitions, tr):
                                transitions.append({"Transition" + str(count_transition): (
                                    current_state, communication, next_state)})
                                count_transition = count_transition + 1

                        i = i + 1

            count_item = count_item + 1



        next_states=[x for x in next_states if not test_final_state(x)]
        current_states = next_states


        received_M_dict=_fast_deepcopy(received_M_dict_new)

        remaining_goals_dict_rep={}
        remaining_goals_dict=_fast_deepcopy(remaining_goals_dict_new)
        for state in current_states:
            if current_states.count(state)>1:
                current_states,received_M_dict,remaining_goals_dict=remove_redundant_states(current_states,received_M_dict,remaining_goals_dict)

        for key in remaining_goals_dict:
            remaining_goals_dict_rep.update({key:[]})
            for remaining_goals in remaining_goals_dict[key]:
                remaining_goals_dict_rep[key].append(system_goals_normal_representation(remaining_goals))


    if len(system) ==1:
        print("No system")
        return None

    final_states=[]
    for s in system:
        if test_final_state({s:system[s]}):
            final_states.append({s:system[s]})

    for final_state in final_states:
        for key in final_state:
            state=final_state[key]
        for name in state:
            if name in dummy_agents:
                dummy_flag=True
            else:
                dummy_flag=False
            substate = state[name]
            current_belief_base = substate[0]
            P = properties_generation(current_belief_base, belief_properties, belief_properties_rep, knowledge_base,
                                      domain, constants, dummy_flag)
            belief_properties = P[0]
            belief_properties_rep = P[1]
            atom_current = P[2]
            atom_current_rep = P[3]
            if key in state_properties_rep.keys():
                state_properties_rep[key][name] = atom_current_rep
            else:
                state_properties_rep.update({key: {name: atom_current_rep}})

    return (system_rep,transitions,state_properties_rep,state_prior_beliefs_rep_dict,belief_properties_rep,system,state_next_states_dict,remaining_goals_dict,final_states)

