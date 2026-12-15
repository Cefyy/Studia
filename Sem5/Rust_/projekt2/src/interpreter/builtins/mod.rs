pub mod control;
pub mod data;
pub mod math;
pub mod text;
pub mod turtle;

use crate::ast::{Expr, Value};
use crate::errors::{LogoError, Span};
use crate::interpreter::{ExecSignal, Interpreter};


/// Zwraca `Ok(Some(signal))` jeśli komenda jest wbudowana, albo `Ok(None)` jeśli należy szukać procedury użytkownika.
pub fn dispatch_builtin(
    interp: &mut Interpreter,
    name: &str,
    raw_args: &[Expr],
    span: Span,
) -> Result<Option<ExecSignal>, LogoError> {

    if let Some(sig) = control::try_eval_special(interp, name, raw_args, span)? {
        return Ok(Some(sig));
    }

    enum Group {
        Control,
        Math,
        Data,
        Turtle,
        Text,
    }

    let group = if control::handles_value_builtin(name) {
        Group::Control
    } else if math::handles(name) {
        Group::Math
    } else if data::handles(name) {
        Group::Data
    } else if turtle::handles(name) {
        Group::Turtle
    } else if text::handles(name) {
        Group::Text
    } else {
        return Ok(None);
    };

    let mut args = Vec::with_capacity(raw_args.len());
    for expr in raw_args {
        args.push(interp.eval_value(expr)?);
    }

    let sig = match group {
        Group::Control => control::eval_value_builtin(interp, name, &args, span)?,
        Group::Math => ExecSignal::Value(math::eval(interp, name, &args, span)?),
        Group::Data => ExecSignal::Value(data::eval(interp, name, &args, span)?),
        Group::Turtle => ExecSignal::Value(turtle::eval(interp, name, &args, span)?),
        Group::Text => ExecSignal::Value(text::eval(interp, name, &args, span)?),
    };

    Ok(Some(sig))
}

pub fn expect_arity(
    name: &str,
    args: &[Value],
    expected: usize,
    span: Span,
) -> Result<(), LogoError> {
    if args.len() != expected {
        return Err(LogoError::Runtime {
            span,
            message: format!(
                "'{name}' expects {expected} argument(s), got {}",
                args.len()
            ),
        });
    }
    Ok(())
}

pub fn expect_num(name: &str, val: &Value, span: Span) -> Result<f64, LogoError> {
    val.as_number().ok_or_else(|| LogoError::Runtime {
        span,
        message: format!("'{name}' expected a number, got {val}"),
    })
}
