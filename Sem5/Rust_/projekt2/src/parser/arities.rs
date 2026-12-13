use std::collections::HashMap;


pub fn default_arities() -> HashMap<String, usize> {
    let entries: &[(&str, usize)] = &[
        // Ruch żółwia 
        ("fd", 1),
        ("forward", 1),
        ("bk", 1),
        ("back", 1),
        ("rt", 1),
        ("right", 1),
        ("lt", 1),
        ("left", 1),
        // Pióro, ekran, kolory i wybór żółwia
        ("pu", 0),
        ("penup", 0),
        ("pd", 0),
        ("pendown", 0),
        ("hideturtle", 0),
        ("showturtle", 0),
        ("clearscreen", 0),
        ("window", 0),
        ("setcolor", 1),
        ("setturtle", 1),
        // Napisy
        ("label", 1),
        ("setlabelheight", 1),
        // Sterowanie przepływem i szablon `foreach`
        ("repeat", 2),
        ("repcount", 0),
        ("if", 2),
        ("stop", 0),
        ("wait", 1),
        ("foreach", 2),
        ("?", 0),
        //  Losowość 
        ("random", 1),
        // Listy i wypisywanie 
        ("pick", 1),
        ("emptyp", 1),
        ("first", 1),
        ("butfirst", 1),
        ("sentence", 2),
        ("print", 1),
    ];

    entries
        .iter()
        .map(|&(name, arity)| (name.to_string(), arity))
        .collect()
}
