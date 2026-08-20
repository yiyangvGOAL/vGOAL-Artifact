import TS_Generation as TG


def getvGOAL():
    """A scalable multi-agent vGOAL example: N independent delivery robots.

    Each robot must move from its start location to its target location on a
    shared corridor of locations 0..5. A move is nondeterministic: it either
    succeeds (the robot reaches the target and its goal is achieved) or fails
    (move_failure -> fatal -> the robot resets). Robots share the same global
    rule sets and differ only in their initial beliefs and goals, so adding an
    agent is a single line in `robots` below.
    """

    # (name, start, target) per robot -- add a line here to add an agent.
    robots = [
        ("R1", 2, 1),
        ("R2", 3, 2),
        ("R3", 4, 3),
        ("R4", 5, 4),
        ("R5", 1, 0),
    ]

    locations = ["0", "1", "2", "3", "4", "5"]

    # Knowledge: static properties derived from the belief base (least fixpoint).
    #   move_failure is fatal; being at any corridor location is safe.
    Knowledge = ["move_failure implies fatal"] + \
                [f"at({loc}) implies safe" for loc in locations]

    # Decisions: if the robot wants to be at p but is not there yet (and is not
    # in a fatal state), it decides to move toward p.
    Decisions = [
        "forall p. a-goal-at(p) and not at(p) and not fatal implies C(p)",
    ]

    # Outcomes: a decided move from the current location y to target x is
    # nondeterministic -- it may succeed or fail.
    Outcomes = [
        "forall y. C(x) and at(y) implies move(y,x)",
        "forall y. C(x) and at(y) implies move_fail(y,x)",
    ]

    # Sent: robots act independently, so there is no communication.
    Sent = []

    # Events: on a fatal error the robot drops its goals and clears its beliefs.
    Events = [
        "fatal implies drop allgoals",
        "fatal implies delete all",
    ]

    # Effects: guarded {pre} outcome {post} belief-base transformations.
    Effects = [
        "{move(y,x) and at(y)} move(y,x) {at(x) and not at(y)}",
        "{move_fail(y,x)} move_fail(y,x) {move_failure}",
    ]

    domain = {"D1": locations}
    constants = locations + ["allother", "all", "_"] + [name for name, _, _ in robots]

    Agents = []
    safety_properties = {}
    for name, start, target in robots:
        belief_base = [f"at({start})"]
        goals = [[f"at({target})"]]          # goal base: one goal, the subgoal set {at(target)}
        Agents.append(TG.Agent(name, belief_base, goals))
        safety_properties[name] = ["safe"]

    prior_beliefs = []
    dummy_agents = []
    Fatal_Failure_Messages = ["move_failure"]
    System_Failure_Messages = ["move_failure"]
    error_properties = ["fatal", "move_failure"]
    Probability = {"move": 0.8, "move_fail": 0.2}

    return (Agents, Knowledge, Decisions, Outcomes, Effects, Sent, Events,
            domain, constants, dummy_agents, prior_beliefs,
            Fatal_Failure_Messages, System_Failure_Messages, safety_properties,
            Fatal_Failure_Messages, error_properties, Probability)
