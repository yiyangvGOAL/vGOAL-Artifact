import ast


def parse_transitions(file_path):
    transitions = {}
    with open(file_path, 'r') as file:
        for line in file:
            if line.strip():
                eval_dict = ast.literal_eval(line.strip())  # safe: parses literals only
                for key, value in eval_dict.items():
                    transitions[key] = value
    return transitions


def find_longest_success_path(transitions):
    start_state = 'I'
    visited = set()
    longest_path = []
    # Precompute the set of states that have an outgoing transition once, instead
    # of rebuilding the list on every is_final_state call (O(n) per call -> O(1)).
    from_states = {t[0] for t in transitions.values()}

    def is_failure_transition(actions):
        failure_keywords = ['fail', 'Crashed']
        return any(any(keyword in str(action).lower() for keyword in failure_keywords)
                   for action in actions)

    def is_final_state(state):
        return state not in from_states

    def dfs(state, current_path):
        nonlocal longest_path

        if state in visited:
            return

        visited.add(state)

        if len(current_path) > len(longest_path) and is_final_state(state):
            longest_path = current_path.copy()

        for trans_name, (from_state, actions, to_state) in transitions.items():
            if from_state == state and not is_failure_transition(actions):
                new_path = current_path + [(trans_name, from_state, actions, to_state)]
                dfs(to_state, new_path)

        visited.remove(state)

    dfs(start_state, [])
    return longest_path


def count_actions(path):
    move_count = 0
    charge_count = 0
    pick_count = 0
    drop_count = 0

    for _, _, actions, _ in path:
        action_str = str(actions).lower()
        if 'move' in action_str:
            move_count += 1
        elif 'charging' in action_str:
            charge_count += 1
        elif 'pick' in action_str:
            pick_count += 1
        elif 'drop' in action_str:
            drop_count += 1

    return move_count, charge_count, pick_count, drop_count


def main():
    file_paths = ['Transition_Information_Before_Refinement.txt', 'Transition_Information_After_Refinement.txt' ] # Replace with your file path
    for file_path in file_paths:
        transitions = parse_transitions(file_path)
        longest_path = find_longest_success_path(transitions)
        if file_path == 'Transition_Information_Before_Refinement.txt':
            f = open("Path_Before_Refinement.txt", "w+")
        else:
            f = open("Path_After_Refinement.txt", "w+")

        if longest_path:
            print("Found longest path without failures:")
            f.write("Found longest path without failures:\n")
            print(f"Path length: {len(longest_path)}")
            f.write(f"Path length: {len(longest_path)}\n")
            move_count, charge_count, pick_count, drop_count = count_actions(longest_path)
            print(f"Number of moves: {move_count}")
            f.write(f"Number of moves: {move_count}\n")
            print(f"Number of charges: {charge_count}")
            f.write(f"Number of charges: {charge_count}\n")
            print(f"Number of picks: {pick_count}")
            f.write(f"Number of picks: {pick_count}\n")
            print(f"Number of drops: {drop_count}")
            f.write(f"Number of drops: {drop_count}\n")
            print("\nDetailed path:")
            f.write("\nDetailed path:\n")
            for trans_name, from_state, actions, to_state in longest_path:
                print(f"{trans_name}: {from_state} -> {to_state}")
                f.write(f"{trans_name}: {from_state} -> {to_state}\n")
                print(f"Actions: {actions}")
                f.write(f"Actions: {actions}\n")
                action_str = str(actions).lower()
                if 'move' in action_str:
                    print("Action type: move")
                elif 'charge' in action_str:
                    print("Action type: charge")
                elif 'pick' in action_str:
                    print("Action type: pick")
                elif 'drop' in action_str:
                    print("Action type: drop")
                else:
                    print("Action type: other")
                print("-" * 50)
        else:
            print("No success path found.")



if __name__ == "__main__":
    main()
