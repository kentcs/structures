module Main where

lower, equal, upper :: [Integer] -> Integer -> [Integer]
lower items pivot = filter (< pivot) items
equal items pivot = filter (== pivot) items
upper items pivot = filter (> pivot) items

quicksort :: [Integer] -> [Integer]
quicksort [] = []
quicksort items@(pivot : _) =
    quicksort (lower items pivot)
        ++ equal items pivot
        ++ quicksort (upper items pivot)

main :: IO ()
main = do
    let original = [3, 1, 3, 2, 0]
    print (quicksort original)
    print original
