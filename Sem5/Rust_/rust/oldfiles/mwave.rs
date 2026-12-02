

fn wave(s: &str) -> Vec<String> {
    s.char_indices()
     .filter_map(|(i,c)| {
        if c.is_whitespace() 
        {
            None
        }
        else {
            Some(format!("{}{}{}",&s[..i],c.to_ascii_uppercase(),&s[i+1..]))
        }
    }).collect()
}
#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_1()
    {
        let expect = ["Hello", "hEllo", "heLlo", "helLo", "hellO"];
        assert_eq!(wave("hello"), expect);
    }
    #[test]
    fn test_2() {
        let expect = ["Codewars", "cOdewars", "coDewars", "codEwars", "codeWars", "codewArs", "codewaRs", "codewarS"];
        assert_eq!(wave("codewars"), expect);
    }

    #[test]
    fn test_3() {
        let expect: [&str; 0] = [];
        assert_eq!(wave(""), expect);
    }
    #[test]
    fn test_4()
    {
        let expect = ["Two words", "tWo words", "twO words", "two Words", "two wOrds", "two woRds", "two worDs", "two wordS"];
        assert_eq!(wave("two words"), expect);
    }
    #[test]
    fn test_5()
    {
       let expect = [" Gap ", " gAp ", " gaP "];
    assert_eq!(wave(" gap "), expect);

    }
}