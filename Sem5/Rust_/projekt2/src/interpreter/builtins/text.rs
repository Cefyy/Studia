use crate::ast::Value;
use crate::errors::{LogoError, Span};
use crate::interpreter::Interpreter;
use crate::interpreter::builtins::{expect_arity, expect_num};

pub fn handles(name: &str) -> bool {
    matches!(name, "label" | "setlabelheight")
}

pub fn eval(
    interp: &mut Interpreter,
    name: &str,
    args: &[Value],
    span: Span,
) -> Result<Option<Value>, LogoError> {
    match name {
        "label" => {
            expect_arity(name, args, 1, span)?;
            interp.scene.label(args[0].as_word_string());
            Ok(None)
        }
        "setlabelheight" => {
            expect_arity(name, args, 1, span)?;
            let height = expect_num(name, &args[0], span)?;
            interp.scene.turtle_mut().label_height = height.abs().max(1.0);
            Ok(None)
        }
        _ => unreachable!(),
    }
}
