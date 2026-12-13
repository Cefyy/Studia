use crate::ast::Value;
use crate::errors::{LogoError, Span};
use crate::interpreter::Interpreter;
use crate::interpreter::builtins::{expect_arity, expect_num};

pub fn handles(name: &str) -> bool {
    name == "random"
}

pub fn eval(
    interp: &mut Interpreter,
    name: &str,
    args: &[Value],
    span: Span,
) -> Result<Option<Value>, LogoError> {
    match name {
        "random" => {
            expect_arity(name, args, 1, span)?;
            let n = expect_num(name, &args[0], span)?;
            if n <= 0.0 || !n.is_finite() {
                return Err(LogoError::Runtime {
                    span,
                    message: format!("'random' expects a positive integer, got {n}"),
                });
            }
            Ok(Some(Value::Number(
                interp.random_usize(n.floor() as usize) as f64,
            )))
        }
        _ => unreachable!(),
    }
}
