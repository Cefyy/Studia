use crate::ast::Value;
use crate::errors::{LogoError, Span};
use crate::interpreter::Interpreter;
use crate::interpreter::builtins::expect_arity;

pub fn handles(name: &str) -> bool {
    matches!(
        name,
        "pick" | "emptyp" | "first" | "butfirst" | "sentence" | "print"
    )
}

pub fn eval(
    interp: &mut Interpreter,
    name: &str,
    args: &[Value],
    span: Span,
) -> Result<Option<Value>, LogoError> {
    match name {
        "pick" => {
            expect_arity(name, args, 1, span)?;
            match &args[0] {
                Value::List(items) => {
                    if items.is_empty() {
                        return Err(LogoError::Runtime {
                            span,
                            message: "'pick' called on empty list".to_string(),
                        });
                    }
                    let idx = interp.random_usize(items.len());
                    Ok(Some(items[idx].clone()))
                }
                other => Err(LogoError::Runtime {
                    span,
                    message: format!("'pick' expected a list, got {other}"),
                }),
            }
        }
        "emptyp" => {
            expect_arity(name, args, 1, span)?;
            Ok(Some(Value::Bool(args[0].is_empty())))
        }
        "first" => {
            expect_arity(name, args, 1, span)?;
            match &args[0] {
                Value::List(items) => items.first().cloned().ok_or_else(|| LogoError::Runtime {
                    span,
                    message: "'first' called on empty list".to_string(),
                }),
                other => {
                    let s = other.as_word_string();
                    let ch = s.chars().next().ok_or_else(|| LogoError::Runtime {
                        span,
                        message: "'first' called on empty word".to_string(),
                    })?;
                    Ok(Value::Word(ch.to_string()))
                }
            }
            .map(Some)
        }
        "butfirst" => {
            expect_arity(name, args, 1, span)?;
            match &args[0] {
                Value::List(items) => {
                    if items.is_empty() {
                        return Err(LogoError::Runtime {
                            span,
                            message: "'butfirst' called on empty list".to_string(),
                        });
                    }
                    Ok(Some(Value::List(items[1..].to_vec())))
                }
                other => {
                    let s = other.as_word_string();
                    let mut chars = s.chars();
                    if chars.next().is_none() {
                        return Err(LogoError::Runtime {
                            span,
                            message: "'butfirst' called on empty word".to_string(),
                        });
                    }
                    Ok(Some(Value::Word(chars.collect())))
                }
            }
        }
        "sentence" => {
            let mut out = Vec::new();
            for a in args {
                match a {
                    Value::List(items) => out.extend(items.iter().cloned()),
                    other => out.push(other.clone()),
                }
            }
            Ok(Some(Value::List(out)))
        }
        "print" => {
            let line: Vec<String> = args.iter().map(ToString::to_string).collect();
            interp.emit_output(line.join(" "));
            Ok(None)
        }
        _ => unreachable!(),
    }
}
