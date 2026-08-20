import TS_Generation as TG
def getvGOAL():
    Knowledge =["move_failure implies fatal",
                     "at(1) implies safe",
                     "at(2) implies safe"]
    Decisions = [
        # AMR goes from P2 to P1, from P1 to P2
        # Generate the precondition for move.
        "forall p. a-goal-at(p) and not at(p) implies C(p)",
    ]
    Outcomes = [
        # from P2,P3 to P1 or from P1 to P2,P3
        "forall y. C(x) and at(y) implies move(y,x)",
        "forall y. C(x) and at(y) implies move_fail(y,x)",
    ]
    Sent = [
    ]
    Events = [
        "fatal implies drop allgoals",
        "fatal implies delete all",
    ]
    Effects = {
        "move": "{at(x) move(x,y) {at(y) and not at(x)}",
        "move_fail": "{true} move_fail(x,y) {move_failure}",
    }
    domain = {"D1": ["A1"]}
    constants = ["0", "1", "2","3", "4", "5", "6", "7", "8",  "9", "10","start","allother", "all", '_',"A1","A2","A3","R","D"]
    belief_base1 = ["at(2)"]
    goal_base1 = ['at(1)']
    safety_properties = {"A1": ["safe"]}
    prior_beliefs = []
    goals1 = [goal_base1]
    Agent1 = TG.Agent("A1", belief_base1, goals1)
    Agents = [Agent1]
    Fatal_Failure_Messgaes = ['move_failure']
    System_Failure_Messages=['move_failure']
    error_properties= ["fatal", "nonfatal",'move_failure']
    Probability = {
        'move': 0.8,
        'move_fail': 0.2,
    }
    #return Agents, knowledge_base, constraints_of_action_generation,enableness_of_actions, action_effects, sent_message_update,event_processing, domain, constants, dummy_agents,prior_beliefs,Fatal_Error_Messgaes,System_Error_Messages,safety_properties, Fatal_Error_Messgaes, error_properties,action_probability
    return Agents, Knowledge, Decisions, Outcomes, Effects, Sent, Events, domain, constants, [], prior_beliefs, Fatal_Failure_Messgaes, System_Failure_Messages, safety_properties, Fatal_Failure_Messgaes, error_properties, Probability
