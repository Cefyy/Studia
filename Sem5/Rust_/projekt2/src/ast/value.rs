#[derive(Debug, Clone, PartialEq)]
pub enum Value {
    Number(f64),
    Word(String),
    Bool(bool),
    List(Vec<Value>),
}

impl std::fmt::Display for Value {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Value::Number(n) => write!(f, "{}", format_logo_number(*n)),
            Value::Word(s) => write!(f, "{s}"),
            Value::Bool(b) => write!(f, "{b}"),
            Value::List(items) => {
                for (i, item) in items.iter().enumerate() {
                    if i > 0 {
                        write!(f, " ")?;
                    }
                    write!(f, "{item}")?;
                }
                Ok(())
            }
        }
    }
}

impl Value {
    pub fn as_number(&self) -> Option<f64> {
        match self {
            Value::Number(n) => Some(*n),
            Value::Word(s) => s.parse::<f64>().ok(),
            _ => None,
        }
    }

    pub fn as_bool(&self) -> Option<bool> {
        match self {
            Value::Bool(b) => Some(*b),
            Value::Word(s) if s.eq_ignore_ascii_case("true") => Some(true),
            Value::Word(s) if s.eq_ignore_ascii_case("false") => Some(false),
            _ => None,
        }
    }

    pub fn as_word_string(&self) -> String {
        match self {
            Value::Number(n) => format_logo_number(*n),
            Value::Word(s) => s.clone(),
            Value::Bool(b) => b.to_string(),
            Value::List(_) => self.to_string(),
        }
    }

    pub fn is_empty(&self) -> bool {
        match self {
            Value::Word(s) => s.is_empty(),
            Value::List(items) => items.is_empty(),
            _ => false,
        }
    }
}

pub fn format_logo_number(n: f64) -> String {
    if n == 0.0 {
        return "0".to_string();
    }
    if (n - n.round()).abs() < 1e-12 && n.abs() < 1e15 {
        format!("{}", n.round() as i64)
    } else {
        format!("{n}")
    }
}
