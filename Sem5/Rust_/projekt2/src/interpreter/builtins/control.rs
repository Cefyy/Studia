use crate::ast::{Expr, ExprKind, ListItem, Value};
use crate::errors::{LogoError, Span};
use crate::interpreter::builtins::{expect_arity, expect_num};
use crate::interpreter::{ExecSignal, Interpreter};

/// Formy specjalne sterowania przepływem operujące na nieewaluowanych blokach `[...]`.
pub fn try_eval_special(
    interp: &mut Interpreter,
    name: &str,
    raw_args: &[Expr],
    span: Span,
) -> Result<Option<ExecSignal>, LogoError> {
    match name {
        "stop" => Ok(Some(ExecSignal::Stop)),
        "repeat" => {
            check_raw_arity(name, raw_args, 2, span)?;
            let count_f = interp.eval_number(&raw_args[0])?;
            if count_f < 0.0 || !count_f.is_finite() {
                return Err(LogoError::Runtime {
                    span,
                    message: format!("'repeat' count must be non-negative, got {count_f}"),
                });
            }
            let count = count_f.floor() as usize;
            let block = expect_block(&raw_args[1], name, span)?;

            interp.env.push_repcount(1);
            let mut result = ExecSignal::Value(None);
            for i in 1..=count {
                interp.env.update_repcount(i);
                match interp.eval_block(&block, raw_args[1].span) {
                    Ok(ExecSignal::Value(v)) => result = ExecSignal::Value(v),
                    Ok(ExecSignal::Stop) => {
                        interp.env.pop_repcount();
                        return Ok(Some(ExecSignal::Stop));
                    }
                    Err(e) => {
                        interp.env.pop_repcount();
                        return Err(e);
                    }
                }
            }
            interp.env.pop_repcount();
            Ok(Some(result))
        }
        "if" => {
            check_raw_arity(name, raw_args, 2, span)?;
            if interp.eval_bool(&raw_args[0])? {
                let block = expect_block(&raw_args[1], name, span)?;
                return interp.eval_block(&block, raw_args[1].span).map(Some);
            }
            Ok(Some(ExecSignal::Value(None)))
        }
        "foreach" => {
            check_raw_arity(name, raw_args, 2, span)?;
            let collection = interp.eval_value(&raw_args[0])?;
            let items: Vec<Value> = match collection {
                Value::List(list) => list,
                other => other
                    .as_word_string()
                    .chars()
                    .map(|ch| Value::Word(ch.to_string()))
                    .collect(),
            };
            let block = expect_block(&raw_args[1], name, span)?;

            interp.env.push_slot(Value::List(vec![]));
            let mut result = ExecSignal::Value(None);
            for item in items {
                interp.env.update_slot(item);
                match interp.eval_block(&block, raw_args[1].span) {
                    Ok(ExecSignal::Value(v)) => result = ExecSignal::Value(v),
                    Ok(ExecSignal::Stop) => {
                        interp.env.pop_slot();
                        return Ok(Some(ExecSignal::Stop));
                    }
                    Err(e) => {
                        interp.env.pop_slot();
                        return Err(e);
                    }
                }
            }
            interp.env.pop_slot();
            Ok(Some(result))
        }
        _ => Ok(None),
    }
}

pub fn handles_value_builtin(name: &str) -> bool {
    matches!(name, "repcount" | "wait" | "?")
}

pub fn eval_value_builtin(
    interp: &mut Interpreter,
    name: &str,
    args: &[Value],
    span: Span,
) -> Result<ExecSignal, LogoError> {
    match name {
        "repcount" => {
            expect_arity(name, args, 0, span)?;
            let count = interp.env.current_repcount().map_or(-1.0, |c| c as f64);
            Ok(ExecSignal::Value(Some(Value::Number(count))))
        }
        "wait" => {
            expect_arity(name, args, 1, span)?;
            let _ = expect_num(name, &args[0], span)?;
            Ok(ExecSignal::Value(None))
        }
        "?" => {
            expect_arity(name, args, 0, span)?;
            let val = interp
                .env
                .current_slot()
                .cloned()
                .ok_or_else(|| LogoError::Runtime {
                    span,
                    message: "'?' used outside of 'foreach'".to_string(),
                })?;
            Ok(ExecSignal::Value(Some(val)))
        }
        _ => unreachable!(),
    }
}

fn expect_block(expr: &Expr, owner: &str, span: Span) -> Result<Vec<ListItem>, LogoError> {
    match &expr.kind {
        ExprKind::List(items) => Ok(items.clone()),
        _ => Err(LogoError::Runtime {
            span,
            message: format!("'{owner}' expected an instruction list [...]"),
        }),
    }
}

fn check_raw_arity(
    name: &str,
    raw_args: &[Expr],
    expected: usize,
    span: Span,
) -> Result<(), LogoError> {
    if raw_args.len() != expected {
        return Err(LogoError::Runtime {
            span,
            message: format!(
                "'{name}' expects {expected} argument(s), got {}",
                raw_args.len()
            ),
        });
    }
    Ok(())
}
