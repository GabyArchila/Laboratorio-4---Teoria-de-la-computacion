import re
from collections import defaultdict
import networkx as nx
import matplotlib.pyplot as plt


class Estado:
    def __init__(self, state_id):
        self.id = state_id
        self.is_final = False

    def __hash__(self):
        return hash(self.id)

    def __eq__(self, other):
        return isinstance(other, Estado) and self.id == other.id

    def __repr__(self):
        return f"Estado({self.id}, final={self.is_final})"


class AFN:
    def __init__(self):
        self.states = set()
        self.transitions = defaultdict(lambda: defaultdict(set))
        self.start_state = None
        self.final_states = set()
        self.state_counter = 0

    def c_estado(self, is_final=False):
        e = Estado(self.state_counter)
        e.is_final = is_final
        self.states.add(e)
        self.state_counter += 1
        if is_final:
            self.final_states.add(e)
        return e

    def n_transicion(self, from_state, to_state, symbol):
        self.transitions[from_state][symbol].add(to_state)

    def epsilon_closure(self, estados):
        closure = set(estados)
        stack = list(estados)

        while stack:
            estado = stack.pop()
            for next_state in self.transitions[estado].get('ε', set()):
                if next_state not in closure:
                    closure.add(next_state)
                    stack.append(next_state)
        return closure

    def simular(self, cadena):
        current_states = self.epsilon_closure({self.start_state})

        for i, simbolo in enumerate(cadena):
            next_states = set()
            for estado in current_states:
                if simbolo in self.transitions[estado]:
                    next_states.update(self.transitions[estado][simbolo])

            if not next_states:

                return False

            current_states = self.epsilon_closure(next_states)

        result = any(estado.is_final for estado in current_states)

        return result

    def visual(self, titulo="AFN"):
        G = nx.DiGraph()
        for estado in self.states:
            G.add_node(estado.id)

        edge_labels = {}
        for origen in self.transitions:
            for simbolo in self.transitions[origen]:
                for destino in self.transitions[origen][simbolo]:
                    key = (origen.id, destino.id)
                    if key in edge_labels:
                        edge_labels[key] += f",{simbolo}"
                    else:
                        edge_labels[key] = simbolo
                    G.add_edge(origen.id, destino.id)

        plt.figure(figsize=(12, 8))
        pos = nx.spring_layout(G, seed=42)

        initial = [self.start_state.id] if self.start_state else []
        final = [e.id for e in self.final_states]
        regular = [e.id for e in self.states if e.id not in final and e.id not in initial]

        if initial:
            nx.draw_networkx_nodes(G, pos, nodelist=initial, node_color='green', node_size=800)
        if final:
            nx.draw_networkx_nodes(G, pos, nodelist=final, node_color='red', node_size=800)
        if regular:
            nx.draw_networkx_nodes(G, pos, nodelist=regular, node_color='lightblue', node_size=700)

        nx.draw_networkx_edges(G, pos, arrowstyle='->', arrowsize=20)
        nx.draw_networkx_labels(G, pos, {e.id: f"q{e.id}" for e in self.states}, font_size=10)
        nx.draw_networkx_edge_labels(G, pos, edge_labels=edge_labels, font_size=8)

        plt.title(titulo)
        plt.axis('off')
        plt.show()


class Thompson:
    def preprocesar_regex(self, regex):
        replacements = {
            '[∗]': '*',
            '[+]': '+',
            '[?]': '?',
            '[e]': 'ε',
            '∗': '*',  # Agregado para manejar el símbolo ∗ directamente
            ' ': ''
        }
        for old, new in replacements.items():
            regex = regex.replace(old, new)
        return regex

    def parse_regex(self, regex):
        regex = self.preprocesar_regex(regex)
        nfa, pos = self.parse_expression(regex, 0)
        if pos != len(regex):
            raise ValueError(f"Caracter extra en posición {pos}: '{regex[pos:]}'")
        return nfa

    def parse_expression(self, regex, pos):
        nfa, pos = self.parse_term(regex, pos)
        while pos < len(regex) and regex[pos] == '|':
            pos += 1
            right_nfa, pos = self.parse_term(regex, pos)
            nfa = self.union(nfa, right_nfa)
        return nfa, pos

    def parse_term(self, regex, pos):
        nfa, pos = self.parse_factor(regex, pos)
        while pos < len(regex) and regex[pos] not in '|)':
            next_nfa, pos = self.parse_factor(regex, pos)
            nfa = self.concatenacion(nfa, next_nfa)
        return nfa, pos

    def parse_factor(self, regex, pos):
        nfa, pos = self.parse_atom(regex, pos)
        if pos < len(regex) and regex[pos] in '*+?':
            if regex[pos] == '*':
                nfa = self.estrella(nfa)
            elif regex[pos] == '+':
                nfa = self.mas(nfa)
            elif regex[pos] == '?':
                nfa = self.opcional(nfa)
            pos += 1
        return nfa, pos

    def parse_atom(self, regex, pos):
        if pos >= len(regex):
            raise ValueError("Fin inesperado de la expresión")

        if regex[pos] == '(':
            pos += 1
            nfa, pos = self.parse_expression(regex, pos)
            if pos >= len(regex) or regex[pos] != ')':
                raise ValueError("Paréntesis no balanceados")
            pos += 1
            return nfa, pos
        elif regex[pos] == 'ε':
            return self.crear_epsilon(), pos + 1
        else:
            return self.crear_simbolo(regex[pos]), pos + 1

    def crear_simbolo(self, char):
        afn = AFN()
        inicio = afn.c_estado()
        fin = afn.c_estado(is_final=True)
        afn.start_state = inicio
        afn.n_transicion(inicio, fin, char)
        return afn

    def crear_epsilon(self):
        afn = AFN()
        inicio = afn.c_estado()
        fin = afn.c_estado(is_final=True)
        afn.start_state = inicio
        afn.n_transicion(inicio, fin, 'ε')
        return afn

    def concatenacion(self, afn1, afn2):
        nuevo_afn = AFN()

        map1 = {}
        for estado in afn1.states:
            nuevo_estado = nuevo_afn.c_estado(is_final=False)
            map1[estado] = nuevo_estado


        map2 = {}
        for estado in afn2.states:
            nuevo_estado = nuevo_afn.c_estado(is_final=estado.is_final)
            map2[estado] = nuevo_estado


        for origen in afn1.transitions:
            for simbolo in afn1.transitions[origen]:
                for destino in afn1.transitions[origen][simbolo]:
                    nuevo_afn.n_transicion(map1[origen], map1[destino], simbolo)


        for origen in afn2.transitions:
            for simbolo in afn2.transitions[origen]:
                for destino in afn2.transitions[origen][simbolo]:
                    nuevo_afn.n_transicion(map2[origen], map2[destino], simbolo)


        for estado_final in afn1.final_states:
            nuevo_afn.n_transicion(map1[estado_final], map2[afn2.start_state], 'ε')

        nuevo_afn.start_state = map1[afn1.start_state]
        nuevo_afn.final_states = {map2[e] for e in afn2.final_states}

        return nuevo_afn

    def union(self, afn1, afn2):
        nuevo_afn = AFN()
        nuevo_inicio = nuevo_afn.c_estado()
        nuevo_fin = nuevo_afn.c_estado(is_final=True)


        map1 = {}
        for estado in afn1.states:
            nuevo_estado = nuevo_afn.c_estado(is_final=False)
            map1[estado] = nuevo_estado

        map2 = {}
        for estado in afn2.states:
            nuevo_estado = nuevo_afn.c_estado(is_final=False)
            map2[estado] = nuevo_estado


        for origen in afn1.transitions:
            for simbolo in afn1.transitions[origen]:
                for destino in afn1.transitions[origen][simbolo]:
                    nuevo_afn.n_transicion(map1[origen], map1[destino], simbolo)

        for origen in afn2.transitions:
            for simbolo in afn2.transitions[origen]:
                for destino in afn2.transitions[origen][simbolo]:
                    nuevo_afn.n_transicion(map2[origen], map2[destino], simbolo)


        nuevo_afn.n_transicion(nuevo_inicio, map1[afn1.start_state], 'ε')
        nuevo_afn.n_transicion(nuevo_inicio, map2[afn2.start_state], 'ε')


        for estado in afn1.final_states:
            nuevo_afn.n_transicion(map1[estado], nuevo_fin, 'ε')
        for estado in afn2.final_states:
            nuevo_afn.n_transicion(map2[estado], nuevo_fin, 'ε')

        nuevo_afn.start_state = nuevo_inicio
        nuevo_afn.final_states = {nuevo_fin}

        return nuevo_afn

    def estrella(self, afn):
        nuevo_afn = AFN()
        nuevo_inicio = nuevo_afn.c_estado(is_final=True)


        estado_map = {}
        for estado in afn.states:
            nuevo_estado = nuevo_afn.c_estado(is_final=False)
            estado_map[estado] = nuevo_estado


        for origen in afn.transitions:
            for simbolo in afn.transitions[origen]:
                for destino in afn.transitions[origen][simbolo]:
                    nuevo_afn.n_transicion(estado_map[origen], estado_map[destino], simbolo)

        nuevo_afn.n_transicion(nuevo_inicio, estado_map[afn.start_state], 'ε')

        for estado_final in afn.final_states:
            nuevo_afn.n_transicion(estado_map[estado_final], estado_map[afn.start_state], 'ε')
            nuevo_afn.n_transicion(estado_map[estado_final], nuevo_inicio, 'ε')

        nuevo_afn.start_state = nuevo_inicio
        nuevo_afn.final_states = {nuevo_inicio}

        return nuevo_afn

    def mas(self, afn):
        afn_copia = self.copiar_afn(afn)
        afn_estrella = self.estrella(afn)
        return self.concatenacion(afn_copia, afn_estrella)

    def opcional(self, afn):
        epsilon_afn = self.crear_epsilon()
        return self.union(afn, epsilon_afn)

    def copiar_afn(self, afn):
        nuevo_afn = AFN()


        estado_map = {}
        for estado in afn.states:
            nuevo_estado = nuevo_afn.c_estado(is_final=estado.is_final)
            estado_map[estado] = nuevo_estado


        for origen in afn.transitions:
            for simbolo in afn.transitions[origen]:
                for destino in afn.transitions[origen][simbolo]:
                    nuevo_afn.n_transicion(estado_map[origen], estado_map[destino], simbolo)


        nuevo_afn.start_state = estado_map[afn.start_state]
        nuevo_afn.final_states = {estado_map[e] for e in afn.final_states}

        return nuevo_afn


def main():
    th = Thompson()
    try:
        with open("Lab4_Entrada_TC.txt", "r", encoding="utf-8") as f:
            for linea in f:
                expresion = linea.strip()
                if not expresion:
                    continue
                try:
                    afn = th.parse_regex(expresion)
                    afn.visual(f"AFN para {expresion}")
                    w = input(f"Ingrese cadena para probar '{expresion}': ")
                    resultado = afn.simular(w)
                    print("SÍ" if resultado else "NO")
                except Exception as e:
                    print(f"Error procesando '{expresion}': {e}")
    except FileNotFoundError:
        print("No se encontró el archivo Lab4_Entrada_TC.txt")


if __name__ == "__main__":
    main()