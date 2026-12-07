module Main where

keepBelow :: Integer -> [Integer] -> [Integer]
keepBelow _ [] = []
keepBelow limit (first : rest)
    | first < limit = first : keepBelow limit rest
    | otherwise     = keepBelow limit rest

main :: IO ()
main = print (keepBelow 3 [3,1,3,2,0])
