use crate::ast::{ProcDef, Value};
use crate::errors::{LogoError, Span};
use std::collections::HashMap;

/// Domyślny limit głębokości stosu wywołań (zabezpieczenie przed nieskończoną rekurencją).
pub const DEFAULT_MAX_RECURSION_DEPTH: usize = 1000;

/// Środowisko wykonania programu LOGO z zasięgiem dynamicznym:
/// - `frames` — stos ramek wywołań procedur (parametry i zmienne lokalne);
/// - `procedures` — definicje procedur użytkownika (`TO ... END`);
/// - `repcount_stack` — stos liczników dla zagnieżdżonych pętli `REPEAT`;
/// - `slot_stack` — stos bieżących elementów `?` dla zagnieżdżonych `FOREACH`.
#[derive(Debug, Clone)]
pub struct Env {
    frames: Vec<HashMap<String, Value>>,
    procedures: HashMap<String, ProcDef>,
    max_recursion_depth: usize,
    repcount_stack: Vec<usize>,
    slot_stack: Vec<Value>,
}

impl Default for Env {
    fn default() -> Self {
        Self::new()
    }
}

impl Env {
    pub fn new() -> Self {
        Self {
            frames: Vec::new(),
            procedures: HashMap::new(),
            max_recursion_depth: DEFAULT_MAX_RECURSION_DEPTH,
            repcount_stack: Vec::new(),
            slot_stack: Vec::new(),
        }
    }

    pub fn set_max_recursion_depth(&mut self, limit: usize) {
        self.max_recursion_depth = limit;
    }

    pub fn define_proc(&mut self, proc_def: ProcDef) {
        self.procedures
            .insert(proc_def.name.to_lowercase(), proc_def);
    }

    pub fn get_proc(&self, name: &str) -> Option<&ProcDef> {
        self.procedures.get(&name.to_lowercase())
    }

    pub fn push_frame(
        &mut self,
        bindings: Vec<(String, Value)>,
        span: Span,
    ) -> Result<(), LogoError> {
        if self.frames.len() >= self.max_recursion_depth {
            return Err(LogoError::Runtime {
                span,
                message: format!(
                    "Maximum recursion depth ({}) exceeded",
                    self.max_recursion_depth
                ),
            });
        }
        let mut frame = HashMap::with_capacity(bindings.len());
        for (name, val) in bindings {
            frame.insert(name.to_lowercase(), val);
        }
        self.frames.push(frame);
        Ok(())
    }

    pub fn pop_frame(&mut self) {
        self.frames.pop();
    }

    pub fn get_var(&self, name: &str) -> Option<&Value> {
        let key = name.to_lowercase();
        for frame in self.frames.iter().rev() {
            if let Some(val) = frame.get(&key) {
                return Some(val);
            }
        }
        None
    }

    pub fn set_local_var(&mut self, name: &str, value: Value) {
        if let Some(frame) = self.frames.last_mut() {
            frame.insert(name.to_lowercase(), value);
        }
    }

    pub fn push_repcount(&mut self, count: usize) {
        self.repcount_stack.push(count);
    }

    pub fn update_repcount(&mut self, count: usize) {
        if let Some(top) = self.repcount_stack.last_mut() {
            *top = count;
        }
    }

    pub fn pop_repcount(&mut self) {
        self.repcount_stack.pop();
    }

    pub fn current_repcount(&self) -> Option<usize> {
        self.repcount_stack.last().copied()
    }

    pub fn push_slot(&mut self, value: Value) {
        self.slot_stack.push(value);
    }

    pub fn update_slot(&mut self, value: Value) {
        if let Some(top) = self.slot_stack.last_mut() {
            *top = value;
        }
    }

    pub fn pop_slot(&mut self) {
        self.slot_stack.pop();
    }

    pub fn current_slot(&self) -> Option<&Value> {
        self.slot_stack.last()
    }
}
