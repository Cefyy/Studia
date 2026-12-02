fn coin_combo(cents: u64) -> [u64; 4] {
    let a = [25,10,5,1];
    let mut res = [0,0,0,0];
    let mut cents1 = cents;
    for (i,v) in a.into_iter().enumerate()
    { 
       res[i]=cents1/v;
       cents1 %= v;
    }   
    res.reverse();
    res
}
#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_1()
    {

        assert_eq!(coin_combo(1), [1, 0, 0, 0]);
    }
    #[test]
    fn test_2() {
        assert_eq!(
            coin_combo(5),
            [0, 1, 0, 0]
        );
    }

    #[test]
    fn test_3() {
        assert_eq!(
            coin_combo(11),
            [1, 0, 1, 0]);
    }
    #[test]
    fn test_4()
    {
         assert_eq!(
            coin_combo(17),
            [2, 1, 1, 0],
        );
    }
    #[test]
    fn test_5()
    {
        assert_eq!(
            coin_combo(30),
            [0, 1, 0, 1]);

    }
}